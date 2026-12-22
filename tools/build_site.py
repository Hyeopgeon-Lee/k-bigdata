#!/usr/bin/env python3
"""Build a crawlable static department site from data/posts.json."""

from __future__ import annotations

import json
import base64
import hashlib
import os
import re
import shutil
import subprocess
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime
from html import escape, unescape
from pathlib import Path
from string import Template
from xml.sax.saxutils import escape as xml_escape
import xml.etree.ElementTree as ET
from urllib.request import urlopen
from admission_build import load_admissions, state_at, enhance_page, round_cards, reorder_home, json_script
from employment_build import load_snapshot, inject as inject_employment
from activity_sort import sort_activity_archive
from activity_promo import articles, enhance_activity_page
from normalize_department_activity_names import normalize_text
from assemble_education_video import assemble_education_video

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "_site"
POSTS_FILE = ROOT / "data" / "posts.json"
TEMPLATE_FILE = ROOT / "tools" / "templates" / "insight.html"
ARCHIVE_TEMPLATE_FILE = ROOT / "tools" / "templates" / "insights-index.html"
SITE_URL = "https://ai.k-bigdata.kr"
DEPARTMENT = "한국폴리텍대학 서울강서캠퍼스 빅데이터소프트웨어공학과"
SOCIAL_IMAGE = f"{SITE_URL}/assets/promo/og-insights.png"
KST = timezone(timedelta(hours=9))
EXCLUDED = {".git", ".github", ".idea", "_site", "tools", "data", "reports"}
STATIC_PAGES = (
    ("", "index.html"),
    ("tour/", "tour/index.html"),
    ("tour/room-8316.html", "tour/room-8316.html"),
    ("tour/room-8320.html", "tour/room-8320.html"),
    ("tour/room-8318.html", "tour/room-8318.html"),
    ("tour/room-8319.html", "tour/room-8319.html"),
    ("ai-software/", "ai-software/index.html"),
    ("data-analysis/", "data-analysis/index.html"),
    ("backend-software/", "backend-software/index.html"),
    ("seoul-it-college/", "seoul-it-college/index.html"),
    ("career-portfolio/", "career-portfolio/index.html"),
    ("employment/", "employment/index.html"),
    ("projects/", "projects/index.html"),
    ("activities/", "activities/index.html"),
    ("activities/project-awards-2026/", "activities/project-awards-2026/index.html"),
    ("activities/seoul-job-fair-ddp-2026/", "activities/seoul-job-fair-ddp-2026/index.html"),
    ("activities/startup-career-lecture-2026/", "activities/startup-career-lecture-2026/index.html"),
    ("activities/highschool-vibecoding-data-2026/", "activities/highschool-vibecoding-data-2026/index.html"),
    ("activities/sesac-hackathon-grand-prize-2025/", "activities/sesac-hackathon-grand-prize-2025/index.html"),
    ("activities/department-funding-2025/", "activities/department-funding-2025/index.html"),
    ("activities/department-reorganization-2025/", "activities/department-reorganization-2025/index.html"),
    ("activities/alumni-ha-jae-hyeong-lecture-2026/", "activities/alumni-ha-jae-hyeong-lecture-2026/index.html"),
    ("activities/teacher-generative-ai-r-training-2026/", "activities/teacher-generative-ai-r-training-2026/index.html"),
    ("activities/teacher-ai-llm-workshop-2026/", "activities/teacher-ai-llm-workshop-2026/index.html"),
    ("activities/public-vibe-coding-class-2026/", "activities/public-vibe-coding-class-2026/index.html"),
    ("activities/dongmyeong-school-vibe-coding-2026/", "activities/dongmyeong-school-vibe-coding-2026/index.html"),
    ("activities/kt-researcher-career-lecture-2026/", "activities/kt-researcher-career-lecture-2026/index.html"),
    ("activities/kopo-777680/", "activities/kopo-777680/index.html"),
    ("activities/kopo-776799/", "activities/kopo-776799/index.html"),
    ("activities/kopo-775379/", "activities/kopo-775379/index.html"),
    ("activities/kopo-775378/", "activities/kopo-775378/index.html"),
    ("activities/kopo-773576/", "activities/kopo-773576/index.html"),
    ("activities/kopo-773180/", "activities/kopo-773180/index.html"),
    ("activities/kopo-770073/", "activities/kopo-770073/index.html"),
    ("activities/kopo-770067/", "activities/kopo-770067/index.html"),
    ("activities/kopo-765955/", "activities/kopo-765955/index.html"),
    ("activities/kopo-765578/", "activities/kopo-765578/index.html"),
    ("activities/kopo-765207/", "activities/kopo-765207/index.html"),
    ("activities/kopo-764159/", "activities/kopo-764159/index.html"),
    ("activities/kopo-764079/", "activities/kopo-764079/index.html"),
    ("activities/kopo-763327/", "activities/kopo-763327/index.html"),
    ("activities/kopo-762843/", "activities/kopo-762843/index.html"),
    ("activities/kopo-762738/", "activities/kopo-762738/index.html"),
    ("activities/kopo-762734/", "activities/kopo-762734/index.html"),
    ("activities/kopo-762378/", "activities/kopo-762378/index.html"),
    ("activities/kopo-762213/", "activities/kopo-762213/index.html"),
    ("activities/kopo-762210/", "activities/kopo-762210/index.html"),
    ("activities/kopo-761430/", "activities/kopo-761430/index.html"),
    ("activities/kopo-761428/", "activities/kopo-761428/index.html"),
    ("activities/kopo-759557/", "activities/kopo-759557/index.html"),
    ("activities/kopo-758416/", "activities/kopo-758416/index.html"),
    ("activities/kopo-758194/", "activities/kopo-758194/index.html"),
    ("activities/kopo-757516/", "activities/kopo-757516/index.html"),
    ("activities/kopo-753631/", "activities/kopo-753631/index.html"),
    ("activities/kopo-753629/", "activities/kopo-753629/index.html"),
    ("activities/kopo-753627/", "activities/kopo-753627/index.html"),
    ("activities/kopo-753243/", "activities/kopo-753243/index.html"),
    ("activities/kopo-753242/", "activities/kopo-753242/index.html"),
    ("activities/kopo-752596/", "activities/kopo-752596/index.html"),
    ("activities/kopo-752594/", "activities/kopo-752594/index.html"),
    ("activities/kopo-750981/", "activities/kopo-750981/index.html"),
    ("activities/kopo-750383/", "activities/kopo-750383/index.html"),
    ("activities/kopo-750362/", "activities/kopo-750362/index.html"),
    ("activities/kopo-750361/", "activities/kopo-750361/index.html"),
    ("activities/kopo-750066/", "activities/kopo-750066/index.html"),
    ("activities/kopo-749927/", "activities/kopo-749927/index.html"),
    ("activities/kopo-749925/", "activities/kopo-749925/index.html"),
    ("activities/kopo-748848/", "activities/kopo-748848/index.html"),
    ("activities/kopo-748474/", "activities/kopo-748474/index.html"),
    ("activities/kopo-747615/", "activities/kopo-747615/index.html"),
    ("activities/kopo-746968/", "activities/kopo-746968/index.html"),
    ("activities/kopo-746591/", "activities/kopo-746591/index.html"),
    ("activities/kopo-746516/", "activities/kopo-746516/index.html"),
    ("activities/kopo-746370/", "activities/kopo-746370/index.html"),
    ("activities/kopo-745968/", "activities/kopo-745968/index.html"),
    ("activities/kopo-745970/", "activities/kopo-745970/index.html"),
    ("activities/kopo-740753/", "activities/kopo-740753/index.html"),
    ("activities/kopo-738808/", "activities/kopo-738808/index.html"),
    ("activities/kopo-738804/", "activities/kopo-738804/index.html"),
    ("activities/kopo-738801/", "activities/kopo-738801/index.html"),
    ("activities/kopo-734731/", "activities/kopo-734731/index.html"),
    ("activities/kopo-734730/", "activities/kopo-734730/index.html"),
    ("activities/kopo-734729/", "activities/kopo-734729/index.html"),
    ("activities/kopo-734728/", "activities/kopo-734728/index.html"),
    ("activities/kopo-734727/", "activities/kopo-734727/index.html"),
    ("activities/kopo-734725/", "activities/kopo-734725/index.html"),
    ("activities/kopo-734721/", "activities/kopo-734721/index.html"),
    ("activities/kopo-727480/", "activities/kopo-727480/index.html"),
    ("activities/kopo-727478/", "activities/kopo-727478/index.html"),
    ("activities/kopo-727476/", "activities/kopo-727476/index.html"),
    ("activities/kopo-727475/", "activities/kopo-727475/index.html"),
    ("activities/kopo-727474/", "activities/kopo-727474/index.html"),
    ("activities/kopo-727473/", "activities/kopo-727473/index.html"),
    ("activities/kopo-727472/", "activities/kopo-727472/index.html"),
    ("activities/kopo-727471/", "activities/kopo-727471/index.html"),
    ("activities/kopo-727469/", "activities/kopo-727469/index.html"),
    ("activities/kopo-727468/", "activities/kopo-727468/index.html"),
    ("activities/kopo-727467/", "activities/kopo-727467/index.html"),
    ("activities/kopo-727466/", "activities/kopo-727466/index.html"),
    ("activities/kopo-727465/", "activities/kopo-727465/index.html"),
    ("activities/kopo-727464/", "activities/kopo-727464/index.html"),
    ("activities/kopo-711758/", "activities/kopo-711758/index.html"),
    ("activities/kopo-707050/", "activities/kopo-707050/index.html"),
    ("activities/kopo-707049/", "activities/kopo-707049/index.html"),
    ("activities/kopo-707048/", "activities/kopo-707048/index.html"),
    ("activities/kopo-707046/", "activities/kopo-707046/index.html"),
    ("activities/kopo-707045/", "activities/kopo-707045/index.html"),
    ("activities/kopo-707043/", "activities/kopo-707043/index.html"),
    ("activities/kopo-707041/", "activities/kopo-707041/index.html"),
    ("activities/kopo-707039/", "activities/kopo-707039/index.html"),
    ("activities/kopo-707038/", "activities/kopo-707038/index.html"),
    ("activities/kopo-707037/", "activities/kopo-707037/index.html"),
    ("activities/kopo-699022/", "activities/kopo-699022/index.html"),
    ("activities/kopo-699020/", "activities/kopo-699020/index.html"),
    ("activities/kopo-699021/", "activities/kopo-699021/index.html"),
    ("activities/kopo-699018/", "activities/kopo-699018/index.html"),
    ("activities/kopo-699017/", "activities/kopo-699017/index.html"),
    ("activities/kopo-699016/", "activities/kopo-699016/index.html"),
    ("activities/kopo-699015/", "activities/kopo-699015/index.html"),
    ("activities/kopo-699014/", "activities/kopo-699014/index.html"),
    ("activities/kopo-699013/", "activities/kopo-699013/index.html"),
    ("activities/kopo-699012/", "activities/kopo-699012/index.html"),
    ("activities/kopo-699011/", "activities/kopo-699011/index.html"),
    ("activities/kopo-699010/", "activities/kopo-699010/index.html"),
    ("activities/kopo-699009/", "activities/kopo-699009/index.html"),
    ("activities/kopo-699008/", "activities/kopo-699008/index.html"),
    ("activities/kopo-699007/", "activities/kopo-699007/index.html"),
    ("activities/kopo-699006/", "activities/kopo-699006/index.html"),
    ("activities/kopo-699005/", "activities/kopo-699005/index.html"),
    ("activities/kopo-676281/", "activities/kopo-676281/index.html"),
    ("activities/kopo-676279/", "activities/kopo-676279/index.html"),
    ("activities/kopo-676278/", "activities/kopo-676278/index.html"),
    ("activities/kopo-676277/", "activities/kopo-676277/index.html"),
    ("activities/kopo-666746/", "activities/kopo-666746/index.html"),
    ("activities/kopo-663560/", "activities/kopo-663560/index.html"),
    ("activities/kopo-663347/", "activities/kopo-663347/index.html"),
    ("activities/kopo-663346/", "activities/kopo-663346/index.html"),
    ("activities/kopo-661751/", "activities/kopo-661751/index.html"),
    ("activities/kopo-661750/", "activities/kopo-661750/index.html"),
    ("activities/kopo-661749/", "activities/kopo-661749/index.html"),
    ("activities/kopo-661745/", "activities/kopo-661745/index.html"),
    ("activities/kopo-661739/", "activities/kopo-661739/index.html"),
    ("activities/kopo-659342/", "activities/kopo-659342/index.html"),
    ("activities/kopo-659341/", "activities/kopo-659341/index.html"),
    ("activities/kopo-659340/", "activities/kopo-659340/index.html"),
    ("activities/kopo-658320/", "activities/kopo-658320/index.html"),
    ("activities/kopo-658312/", "activities/kopo-658312/index.html"),
    ("activities/kopo-661742/", "activities/kopo-661742/index.html"),
    ("activities/kopo-658306/", "activities/kopo-658306/index.html"),
    ("activities/kopo-658296/", "activities/kopo-658296/index.html"),
    ("activities/kopo-658288/", "activities/kopo-658288/index.html"),
    ("activities/kopo-658279/", "activities/kopo-658279/index.html"),
    ("activities/kopo-633740/", "activities/kopo-633740/index.html"),
    ("activities/kopo-633739/", "activities/kopo-633739/index.html"),
    ("activities/kopo-633735/", "activities/kopo-633735/index.html"),
    ("activities/kopo-633737/", "activities/kopo-633737/index.html"),
    ("activities/kopo-633734/", "activities/kopo-633734/index.html"),
    ("activities/kopo-621351/", "activities/kopo-621351/index.html"),
    ("activities/kopo-621350/", "activities/kopo-621350/index.html"),
    ("activities/kopo-619223/", "activities/kopo-619223/index.html"),
    ("activities/kopo-616738/", "activities/kopo-616738/index.html"),
    ("activities/kopo-612409/", "activities/kopo-612409/index.html"),
    ("activities/kopo-602151/", "activities/kopo-602151/index.html"),
    ("activities/kopo-602150/", "activities/kopo-602150/index.html"),
    ("activities/kopo-614467/", "activities/kopo-614467/index.html"),
    ("activities/kopo-614469/", "activities/kopo-614469/index.html"),
    ("activities/kopo-602149/", "activities/kopo-602149/index.html"),
    ("activities/kopo-602148/", "activities/kopo-602148/index.html"),
    ("activities/kopo-602147/", "activities/kopo-602147/index.html"),
    ("activities/kopo-602146/", "activities/kopo-602146/index.html"),
    ("activities/kopo-602144/", "activities/kopo-602144/index.html"),
    ("activities/kopo-602143/", "activities/kopo-602143/index.html"),
    ("activities/kopo-602142/", "activities/kopo-602142/index.html"),
    ("activities/kopo-602140/", "activities/kopo-602140/index.html"),
    ("activities/kopo-591405/", "activities/kopo-591405/index.html"),
    ("activities/kopo-591404/", "activities/kopo-591404/index.html"),
    ("activities/kopo-591403/", "activities/kopo-591403/index.html"),
    ("activities/kopo-591400/", "activities/kopo-591400/index.html"),
    ("activities/kopo-591398/", "activities/kopo-591398/index.html"),
    ("activities/kopo-591394/", "activities/kopo-591394/index.html"),
    ("activities/kopo-591392/", "activities/kopo-591392/index.html"),
    ("activities/kopo-591387/", "activities/kopo-591387/index.html"),
    ("activities/kopo-583305/", "activities/kopo-583305/index.html"),
    ("activities/kopo-583306/", "activities/kopo-583306/index.html"),
    ("activities/kopo-562838/", "activities/kopo-562838/index.html"),
    ("activities/kopo-558498/", "activities/kopo-558498/index.html"),
    ("activities/kopo-558040/", "activities/kopo-558040/index.html"),
    ("activities/kopo-558038/", "activities/kopo-558038/index.html"),
    ("activities/kopo-554577/", "activities/kopo-554577/index.html"),
    ("activities/kopo-554578/", "activities/kopo-554578/index.html"),
    ("activities/kopo-554579/", "activities/kopo-554579/index.html"),
    ("activities/kopo-553753/", "activities/kopo-553753/index.html"),
    ("activities/kopo-553751/", "activities/kopo-553751/index.html"),
    ("activities/kopo-551221/", "activities/kopo-551221/index.html"),
    ("activities/kopo-548819/", "activities/kopo-548819/index.html"),
    ("activities/kopo-547654/", "activities/kopo-547654/index.html"),
    ("activities/kopo-546863/", "activities/kopo-546863/index.html"),
    ("activities/kopo-545134/", "activities/kopo-545134/index.html"),
    ("activities/kopo-545135/", "activities/kopo-545135/index.html"),
    ("activities/kopo-545133/", "activities/kopo-545133/index.html"),
    ("activities/kopo-542542/", "activities/kopo-542542/index.html"),
    ("activities/kopo-542541/", "activities/kopo-542541/index.html"),
    ("activities/kopo-539052/", "activities/kopo-539052/index.html"),
    ("activities/kopo-538678/", "activities/kopo-538678/index.html"),
    ("activities/kopo-538126/", "activities/kopo-538126/index.html"),
    ("activities/kopo-538124/", "activities/kopo-538124/index.html"),
    ("activities/kopo-536528/", "activities/kopo-536528/index.html"),
    ("activities/kopo-536526/", "activities/kopo-536526/index.html"),
    ("activities/kopo-534256/", "activities/kopo-534256/index.html"),
    ("activities/kopo-534254/", "activities/kopo-534254/index.html"),
    ("activities/kopo-532685/", "activities/kopo-532685/index.html"),
    ("activities/kopo-528004/", "activities/kopo-528004/index.html"),
    ("activities/kopo-528003/", "activities/kopo-528003/index.html"),
    ("activities/kopo-527126/", "activities/kopo-527126/index.html"),
    ("activities/kopo-522779/", "activities/kopo-522779/index.html"),
    ("activities/kopo-522124/", "activities/kopo-522124/index.html"),
    ("activities/kopo-521877/", "activities/kopo-521877/index.html"),
    ("activities/kopo-518199/", "activities/kopo-518199/index.html"),
    ("activities/kopo-518197/", "activities/kopo-518197/index.html"),
    ("activities/kopo-516897/", "activities/kopo-516897/index.html"),
    ("activities/kopo-516851/", "activities/kopo-516851/index.html"),
    ("activities/kopo-516833/", "activities/kopo-516833/index.html"),
    ("activities/kopo-516832/", "activities/kopo-516832/index.html"),
    ("activities/kopo-512392/", "activities/kopo-512392/index.html"),
    ("activities/kopo-512068/", "activities/kopo-512068/index.html"),
    ("activities/kopo-511067/", "activities/kopo-511067/index.html"),
    ("activities/kopo-509746/", "activities/kopo-509746/index.html"),
    ("activities/kopo-509708/", "activities/kopo-509708/index.html"),
    ("activities/kopo-507013/", "activities/kopo-507013/index.html"),
    ("activities/kopo-504775/", "activities/kopo-504775/index.html"),
    ("activities/kopo-504258/", "activities/kopo-504258/index.html"),
    ("activities/kopo-504250/", "activities/kopo-504250/index.html"),
    ("activities/kopo-501832/", "activities/kopo-501832/index.html"),
    ("activities/kopo-501202/", "activities/kopo-501202/index.html"),
    ("activities/kopo-500990/", "activities/kopo-500990/index.html"),
    ("activities/kopo-500785/", "activities/kopo-500785/index.html"),
    ("activities/kopo-500206/", "activities/kopo-500206/index.html"),
    ("activities/kopo-500205/", "activities/kopo-500205/index.html"),
    ("activities/kopo-499817/", "activities/kopo-499817/index.html"),
    ("activities/kopo-499350/", "activities/kopo-499350/index.html"),
    ("activities/kopo-499135/", "activities/kopo-499135/index.html"),
    ("activities/kopo-498894/", "activities/kopo-498894/index.html"),
    ("activities/kopo-498290/", "activities/kopo-498290/index.html"),
    ("activities/kopo-497840/", "activities/kopo-497840/index.html"),
    ("activities/kopo-497019/", "activities/kopo-497019/index.html"),
    ("activities/kopo-491736/", "activities/kopo-491736/index.html"),
    ("activities/kopo-490345/", "activities/kopo-490345/index.html"),
    ("activities/kopo-486822/", "activities/kopo-486822/index.html"),
    ("activities/kopo-486358/", "activities/kopo-486358/index.html"),
    ("activities/kopo-485605/", "activities/kopo-485605/index.html"),
    ("activities/kopo-485394/", "activities/kopo-485394/index.html"),
    ("activities/kopo-483717/", "activities/kopo-483717/index.html"),
    ("activities/kopo-482129/", "activities/kopo-482129/index.html"),
    ("activities/kopo-481777/", "activities/kopo-481777/index.html"),
    ("activities/kopo-481308/", "activities/kopo-481308/index.html"),
    ("activities/kopo-480598/", "activities/kopo-480598/index.html"),
    ("activities/kopo-479985/", "activities/kopo-479985/index.html"),
    ("activities/kopo-479983/", "activities/kopo-479983/index.html"),
    ("activities/kopo-478685/", "activities/kopo-478685/index.html"),
    ("activities/kopo-478684/", "activities/kopo-478684/index.html"),
    ("activities/kopo-478683/", "activities/kopo-478683/index.html"),
    ("activities/kopo-475993/", "activities/kopo-475993/index.html"),
    ("activities/kopo-475988/", "activities/kopo-475988/index.html"),
    ("activities/kopo-475984/", "activities/kopo-475984/index.html"),
    ("activities/kopo-474640/", "activities/kopo-474640/index.html"),
    ("activities/kopo-474345/", "activities/kopo-474345/index.html"),
    ("activities/kopo-471961/", "activities/kopo-471961/index.html"),
    ("activities/kopo-471648/", "activities/kopo-471648/index.html"),
    ("activities/kopo-469747/", "activities/kopo-469747/index.html"),
    ("activities/kopo-469475/", "activities/kopo-469475/index.html"),
    ("activities/kopo-468628/", "activities/kopo-468628/index.html"),
    ("activities/kopo-467181/", "activities/kopo-467181/index.html"),
    ("activities/kopo-466253/", "activities/kopo-466253/index.html"),
    ("activities/kopo-466128/", "activities/kopo-466128/index.html"),
    ("activities/kopo-464839/", "activities/kopo-464839/index.html"),
    ("activities/kopo-464638/", "activities/kopo-464638/index.html"),
    ("activities/kopo-464391/", "activities/kopo-464391/index.html"),
    ("activities/kopo-464124/", "activities/kopo-464124/index.html"),
    ("activities/kopo-463924/", "activities/kopo-463924/index.html"),
    ("activities/kopo-463762/", "activities/kopo-463762/index.html"),
    ("activities/kopo-463357/", "activities/kopo-463357/index.html"),
    ("activities/kopo-462836/", "activities/kopo-462836/index.html"),
    ("activities/kopo-461556/", "activities/kopo-461556/index.html"),
    ("activities/kopo-459871/", "activities/kopo-459871/index.html"),
    ("activities/kopo-459546/", "activities/kopo-459546/index.html"),
    ("activities/kopo-459618/", "activities/kopo-459618/index.html"),
    ("activities/kopo-454696/", "activities/kopo-454696/index.html"),
    ("activities/kopo-454182/", "activities/kopo-454182/index.html"),
    ("activities/kopo-453392/", "activities/kopo-453392/index.html"),
    ("activities/kopo-448025/", "activities/kopo-448025/index.html"),
    ("activities/kopo-448023/", "activities/kopo-448023/index.html"),
    ("activities/kopo-448020/", "activities/kopo-448020/index.html"),
    ("activities/kopo-448019/", "activities/kopo-448019/index.html"),
    ("activities/kopo-446176/", "activities/kopo-446176/index.html"),
    ("activities/kopo-446171/", "activities/kopo-446171/index.html"),
    ("activities/kopo-445461/", "activities/kopo-445461/index.html"),
    ("activities/kopo-445458/", "activities/kopo-445458/index.html"),
    ("activities/kopo-445198/", "activities/kopo-445198/index.html"),
    ("activities/kopo-443897/", "activities/kopo-443897/index.html"),
    ("activities/kopo-443890/", "activities/kopo-443890/index.html"),
    ("activities/social-data-career-trends/", "activities/social-data-career-trends/index.html"),
    ("activities/gangseo-job-fair-2026/", "activities/gangseo-job-fair-2026/index.html"),
    ("admission/2027/", "tools/templates/admission.html"),
    ("privacy.html", "privacy.html"),
)


def html(value: object) -> str:
    return escape(str(value or ""), quote=True)


def load_posts() -> list[dict]:
    posts = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
    required = {"slug", "date", "title", "excerpt", "source", "sourceUrl", "connection"}
    seen: set[str] = set()
    for post in posts:
        missing = sorted(required.difference(post))
        if missing:
            raise ValueError(f"{post.get('slug', 'unknown')}: missing {', '.join(missing)}")
        if post["slug"] in seen:
            raise ValueError(f"Duplicate slug: {post['slug']}")
        seen.add(post["slug"])
        datetime.strptime(post["date"], "%Y-%m-%d")
    return sorted(posts, key=lambda item: (item["date"], item["slug"]), reverse=True)


def copy_public_files() -> None:
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)
    for item in ROOT.iterdir():
        if item.name in EXCLUDED or item.name in {"README.md", ".gitignore", "sitemap.xml"}:
            continue
        target = OUTPUT / item.name
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)


def install_full_resolution_ddp_photos() -> None:
    """Publish untouched 1536x1152 JPEG originals from base64 source files.

    The archive keeps the original bytes as source-controlled text so the
    static-site build can restore them without recompression or resizing.
    """
    images = (
        ("ddp-seoul-jobfair-2026-year1", 433738,
         "a47d897908bdf38e3c7c52d9107d79cd9e6eb350d405f92860bb915756f2220c"),
        ("ddp-seoul-jobfair-2026-year2", 492844,
         "98ee7b019adca4667d5ee40887d5c85bcabea07e6b5e6bc71edf4a9ca8fefc47"),
    )
    folder = OUTPUT / "assets" / "activities"
    folder.mkdir(parents=True, exist_ok=True)
    for name, byte_count, sha256 in images:
        source = ROOT / "data" / (name + ".jpg.b64")
        payload = base64.b64decode(source.read_text(encoding="ascii").strip(), validate=True)
        if len(payload) != byte_count or hashlib.sha256(payload).hexdigest() != sha256:
            raise ValueError(f"Original event photo failed integrity check: {name}")
        (folder / (name + ".jpg")).write_bytes(payload)


def install_ddp_event_video() -> None:
    """Restore the original 1080x1920 silent MP4 without resizing or recompression.

    Split base64 sources avoid large-media transfer limits; only the decoded
    video is published. SHA-256 ensures an exact reconstruction.
    """
    target = OUTPUT / "assets" / "activities" / "ddp-seoul-jobfair-2026-demo.mp4"
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with target.open("wb") as output:
        for part in range(12):
            source = ROOT / "data" / "ddp-job-fair-2026-video" / f"part{part:02d}.txt"
            encoded = "".join(source.read_text(encoding="ascii").split())
            block = base64.b64decode(encoded, validate=True)
            digest.update(block)
            output.write(block)
    if digest.hexdigest() != "c4d5e874569855e50b5e077735c3b45487e3a4fb14ac415f7640ce670a3319e1":
        target.unlink(missing_ok=True)
        raise ValueError("DDP event video failed source integrity verification")


def post_url(post: dict) -> str:
    return f"{SITE_URL}/insights/{post['slug']}/"


def compact_json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def learning_context(post: dict) -> tuple[list[str], str]:
    tag = post.get("tag", "").upper()
    if "입학" in tag:
        return (
            ["공식 모집요강에서 지원 자격과 일정을 확인하기", "교과목 이름보다 공개된 학생 프로젝트를 비교하기", "상담을 통해 기초부터 포트폴리오까지의 학습 흐름 확인하기"],
            "지원 전에는 공식 모집요강과 학생 결과물을 함께 살펴보고, 자신의 관심 분야가 AI·데이터·백엔드·클라우드 가운데 어디와 연결되는지 질문해 보세요.",
        )
    if "DATA" in tag:
        return (
            ["분석에 필요한 데이터의 출처와 품질 확인하기", "SQL·Python으로 재현 가능한 분석 과정 설계하기", "결과를 시각화와 소프트웨어 기능으로 전달하기"],
            "이 이슈를 수업 프로젝트로 확장한다면 공개데이터를 수집·정제하고, 분석 결과를 사용자가 탐색할 수 있는 작은 서비스로 구현해 볼 수 있습니다.",
        )
    if "CLOUD" in tag or "SW" in tag:
        return (
            ["사용자 요구사항을 API와 데이터 구조로 나누기", "배포·확장·장애 대응 조건까지 함께 설계하기", "코드·테스트·운영 기록을 포트폴리오로 남기기"],
            "이 이슈를 수업 프로젝트로 확장한다면 핵심 기능을 API로 구현하고, 컨테이너와 클라우드 환경에서 배포·관측하는 과정까지 검증해 볼 수 있습니다.",
        )
    return (
        ["기사의 주장과 원문 근거를 구분해 확인하기", "AI 기능에 필요한 데이터와 평가 기준 정의하기", "모델 결과를 API·화면·클라우드 운영으로 연결하기"],
        "이 이슈를 수업 프로젝트로 확장한다면 해결할 문제와 평가 기준을 먼저 정하고, 데이터 준비부터 AI 기능·백엔드 API·사용자 화면까지 작은 프로토타입으로 검증해 볼 수 있습니다.",
    )


def render_related(posts: list[dict], current: dict) -> str:
    related = [post for post in posts if post["slug"] != current["slug"] and post.get("tag") == current.get("tag")]
    if len(related) < 3:
        selected = {post["slug"] for post in related}
        related.extend(
            post for post in posts
            if post["slug"] != current["slug"] and post["slug"] not in selected
        )
    items = []
    for post in related[:3]:
        items.append(
            f'<li><a href="/insights/{html(post["slug"])}/">'
            f'<time datetime="{html(post["date"])}">{html(post["date"].replace("-", "."))}</time>'
            f'<strong>{html(post["title"])}</strong></a></li>'
        )
    return "".join(items)


def render_body(post: dict) -> str:
    paragraphs = []
    source_prefix = f"{post['source']}이(가)"
    source_credit = f"출처 ‘{post['source']}’는"
    for paragraph in post.get("body", []):
        text = str(paragraph).strip()
        if text and text != str(post["connection"]).strip():
            paragraphs.append(f"<p>{html(text.replace(source_prefix, source_credit))}</p>")

    sections = []
    for index, section in enumerate(post.get("sections", []), 1):
        heading = str(section.get("heading", "")).strip()
        section_paragraphs = "".join(
            f"<p>{html(paragraph)}</p>"
            for paragraph in section.get("paragraphs", [])
            if str(paragraph).strip()
        )
        bullets = section.get("bullets", [])
        bullet_list = ""
        if bullets:
            bullet_list = '<ul class="article-points">' + "".join(
                f"<li>{html(bullet)}</li>" for bullet in bullets if str(bullet).strip()
            ) + "</ul>"
        extra = ""
        if section.get("table"):
            table = section["table"]
            extra += '<div class="article-table" role="region" tabindex="0" aria-label="' + html(heading) + '"><table><caption>' + html(table.get("caption", heading)) + '</caption><thead><tr>'
            extra += ''.join(f'<th scope="col">{html(cell)}</th>' for cell in table['headers']) + '</tr></thead><tbody>'
            extra += ''.join('<tr>' + ''.join(f'<td>{html(cell)}</td>' for cell in row) + '</tr>' for row in table['rows'])
            extra += '</tbody></table></div>'
        if section.get("code"):
            extra += '<pre class="article-code"><code>' + html(section['code']) + '</code></pre>'
        if section.get("references"):
            extra += '<p class="section-sources">근거 자료 · ' + ' · '.join(
                f'<a href="{html(ref["url"])}" target="_blank" rel="noopener noreferrer">{html(ref["title"])}</a>'
                for ref in section['references']) + '</p>'
        if heading or section_paragraphs or bullet_list or extra:
            sections.append(
                f'<section class="article-section" id="section-{index}">'
                f"<h2>{html(heading)}</h2>{section_paragraphs}{bullet_list}{extra}"
                "</section>"
            )

    rendered = "".join(paragraphs + sections)
    return rendered or f"<p>{html(post['excerpt'])}</p>"


def render_post(template: Template, posts: list[dict], post: dict) -> str:
    url = post_url(post)
    body = render_body(post)
    default_learning_points, default_project_prompt = learning_context(post)
    learning_points = post.get("learningPoints") or default_learning_points
    project_prompt = post.get("projectPrompt") or default_project_prompt
    toc = '<nav class="article-toc" aria-label="글 목차"><strong>이 글에서 알아볼 내용</strong><ol>' + ''.join(
        f'<li><a href="#section-{index}">{html(section["heading"])}</a></li>'
        for index, section in enumerate(post.get('sections', []), 1)) + '</ol></nav>'
    references = post.get('references') or [{"title":post['source'], "url":post['sourceUrl']}]
    reference_links = '<ul>' + ''.join(f'<li><a href="{html(ref["url"])}" target="_blank" rel="noopener noreferrer">{html(ref["title"])}</a></li>' for ref in references) + '</ul>'
    schema = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "description": post["excerpt"],
        "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "datePublished": f"{post['date']}T06:00:00+09:00",
        "dateModified": f"{post.get('lastModified', post['date'])}T06:00:00+09:00",
        "image": SOCIAL_IMAGE,
        "inLanguage": "ko-KR",
        "isBasedOn": post["sourceUrl"],
        "author": {
            "@type": "Organization",
            "name": "빅데이터소프트웨어공학과",
            "url": f"{SITE_URL}/",
            "parentOrganization": {
                "@type": "CollegeOrUniversity",
                "name": "한국폴리텍대학 서울강서캠퍼스",
            },
        },
        "publisher": {
            "@type": "EducationalOrganization",
            "name": DEPARTMENT,
            "url": f"{SITE_URL}/",
        },
    }
    return template.safe_substitute(
        title=html(post["title"]),
        description=html(post["excerpt"]),
        canonical_url=html(url),
        tag=html(post.get("tag", "AI · IT INSIGHT")),
        date_iso=html(post["date"]),
        date_display=html(post["date"].replace("-", ".")),
        source=html(post["source"]),
        source_url=html(post["sourceUrl"]),
        body=body,
        connection=html(post["connection"]),
        learning_points="".join(f"<li>{html(point)}</li>" for point in learning_points),
        project_prompt=html(project_prompt),
        toc=toc,
        references=reference_links,
        related=render_related(posts, post),
        schema=compact_json(schema),
        social_image=SOCIAL_IMAGE,
        guide_url='/data-analysis/' if 'DATA' in post.get('tag','').upper() else '/backend-software/' if any(t in post.get('tag','').upper() for t in ('CLOUD','SW','BACKEND','API')) else '/seoul-it-college/' if '입학' in post.get('tag','') else '/ai-software/',
    )


def render_story_cards(posts: list[dict], limit: int | None = 6) -> str:
    cards = []
    selected = posts if limit is None else posts[:limit]
    for post in selected:
        cards.append(
            '<article class="story-card">'
            '<div class="story-meta">'
            f'<span class="story-tag">{html(post.get("tag", "AI · IT"))}</span>'
            f'<time datetime="{html(post["date"])}">{html(post["date"].replace("-", "."))}</time>'
            '</div>'
            f'<h3>{html(post["title"])}</h3>'
            f'<p>{html(post["excerpt"])}</p>'
            f'<a href="/insights/{html(post["slug"])}/" aria-label="{html(post["title"])} 자세히 읽기">'
            '인사이트 읽기 <span aria-hidden="true">→</span></a>'
            '</article>'
        )
    return "\n            ".join(cards)


def render_latest_activities(limit: int = 3) -> str:
    """Show the latest real student/campus activities; no hard-coded news drift."""
    raw = (ROOT / "activities/index.html").read_text(encoding="utf-8")
    candidates = []
    for order, card in enumerate(re.findall(r'<article class="activity-card">.*?</article>', raw, re.S)):
        match = re.search(r'<h3><a href="(/activities/[^"]+/)">(.*?)</a></h3><p>(.*?)</p>', card, re.S)
        when = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})"', card)
        if not match or not when:
            continue
        href, raw_title, raw_summary = match.groups()
        if not (ROOT / href.lstrip('/') / 'index.html').is_file():
            continue
        clean = lambda text: unescape(re.sub(r'<[^>]+>', ' ', text)).strip()
        title = clean(raw_title)
        summary = clean(raw_summary)
        if not title:
            continue
        candidates.append((when.group(1), order, href, title, summary))
    candidates.sort(key=lambda row: (row[0], -row[1]), reverse=True)
    if len(candidates) < limit:
        raise ValueError("Not enough published activities for homepage")
    output = []
    for dt, _, href, title, summary in candidates[:limit]:
        concise_title = title if len(title) <= 37 else title[:36].rstrip() + '…'
        concise_summary = summary if len(summary) <= 77 else summary[:76].rstrip() + '…'
        output.append(
            f'<a class="news-activity-card" href="{html(href)}">'
            f'<time datetime="{html(dt)}">{html(dt.replace("-", "."))}</time>'
            f'<strong>{html(concise_title)}</strong>'
            f'<span>{html(concise_summary)}</span><b>자세히 보기 →</b></a>'
        )
    return '\n            '.join(output)


def update_home(posts: list[dict]) -> None:
    home_file = OUTPUT / "index.html"
    home = home_file.read_text(encoding="utf-8")
    pattern = re.compile(r"(<!-- GENERATED_STORIES_START -->).*?(<!-- GENERATED_STORIES_END -->)", re.DOTALL)
    home, count = pattern.subn(
        lambda match: f"{match.group(1)}\n            {render_story_cards(posts)}\n            {match.group(2)}",
        home,
    )
    if count != 1:
        raise ValueError("Homepage story marker was not found exactly once")
    activity_pattern = re.compile(r"(<!-- GENERATED_ACTIVITY_HOME_START -->).*?(<!-- GENERATED_ACTIVITY_HOME_END -->)", re.DOTALL)
    home, activity_count = activity_pattern.subn(
        lambda match: match.group(1) + "\n            " + render_latest_activities(3) + "\n            " + match.group(2),
        home,
    )
    if activity_count != 1:
        raise ValueError("Homepage latest activity marker was not found exactly once")
    home_file.write_text(home, encoding="utf-8")


def write_archive(posts: list[dict]) -> None:
    template = Template(ARCHIVE_TEMPLATE_FILE.read_text(encoding="utf-8"))
    latest_date = max(p.get("lastModified", p["date"]) for p in posts) if posts else date.today().isoformat()
    archive = template.safe_substitute(cards=render_story_cards(posts, limit=None), latest_date=latest_date)
    target = OUTPUT / "insights" / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(archive, encoding="utf-8")


def git_last_modified(path: str) -> str:
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%aI", "--", path],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        return result[:10] if result else date.today().isoformat()
    except (OSError, subprocess.CalledProcessError):
        return date.today().isoformat()


def write_sitemap(posts: list[dict]) -> None:
    urls = [
        (f"{SITE_URL}/{relative_url}", max(git_last_modified(source_path), git_last_modified('data/admissions.json'), git_last_modified('tools/admission_build.py')) if relative_url in ('','admission/2027/') else git_last_modified(source_path))
        for relative_url, source_path in STATIC_PAGES
    ]
    # Historical URLs are enumerated above. Include newly published archive
    # cards without requiring a manually maintained extra sitemap entry.
    listed = {relative_url for relative_url, _ in STATIC_PAGES}
    for slug in articles():
        relative_url = f"activities/{slug}/"
        if relative_url not in listed:
            urls.append((f"{SITE_URL}/{relative_url}", git_last_modified(f"activities/{slug}/index.html")))
    if posts:
        urls.append((f"{SITE_URL}/insights/", max(p.get('lastModified',p['date']) for p in posts)))
    urls.extend((post_url(post), post.get("lastModified", post["date"])) for post in posts)
    entries = "\n".join(
        "  <url>\n"
        f"    <loc>{xml_escape(url)}</loc>\n"
        f"    <lastmod>{xml_escape(modified)}</lastmod>\n"
        "  </url>"
        for url, modified in urls
    )
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>\n"
    )
    (OUTPUT / "sitemap.xml").write_text(sitemap, encoding="utf-8")


def write_feed(posts: list[dict]) -> None:
    items = []
    for post in posts[:20]:
        published = datetime.combine(datetime.strptime(post["date"], "%Y-%m-%d").date(), time(6), tzinfo=KST)
        url = post_url(post)
        items.append(
            "    <item>\n"
            f"      <title>{xml_escape(post['title'])}</title>\n"
            f"      <link>{xml_escape(url)}</link>\n"
            f"      <guid isPermaLink=\"true\">{xml_escape(url)}</guid>\n"
            f"      <pubDate>{format_datetime(published)}</pubDate>\n"
            f"      <description>{xml_escape(render_body(post))}</description>\n"
            f"      <source url=\"{xml_escape(post['sourceUrl'], {'\"':'&quot;'})}\">{xml_escape(post['source'])}</source>\n"
            "    </item>\n"
        )
    feed = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        "    <title>빅데이터소프트웨어공학과 AI·IT 인사이트</title>\n"
        f"    <link>{SITE_URL}/</link>\n"
        "    <description>AI·데이터·클라우드 기술 흐름을 학과 교육과 진로 관점에서 소개합니다.</description>\n"
        "    <language>ko-KR</language>\n"
        + "".join(items)
        + "  </channel>\n"
        "</rss>\n"
    )
    (OUTPUT / "feed.xml").write_text(feed, encoding="utf-8")


def update_content_lastmod(snapshot):
    previous={}
    if not os.environ.get('OFFLINE_BUILD'):
        try:
            with urlopen(f'{SITE_URL}/content-manifest.json',timeout=10) as response:previous=json.load(response)
        except Exception:pass
    tree=ET.parse(OUTPUT/'sitemap.xml');namespace={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
    current={};today=datetime.fromisoformat(os.environ.get('BUILD_TIME') or datetime.now(KST).isoformat()).astimezone(KST).date().isoformat()
    for entry in tree.getroot():
        url=entry.find('s:loc',namespace).text
        relative=url.removeprefix(SITE_URL+'/')
        path=OUTPUT/(relative+'index.html' if not Path(relative).suffix else relative)
        if not path.is_file():raise ValueError(f'Sitemap target missing: {url}')
        digest=hashlib.sha256(path.read_bytes()).hexdigest();old=previous.get(url,{})
        modified=old.get('lastmod',today) if old.get('hash')==digest else today
        current[url]={'hash':digest,'lastmod':modified}
        entry.find('s:lastmod',namespace).text=modified
    ET.register_namespace('',namespace['s']);tree.write(OUTPUT/'sitemap.xml',encoding='utf-8',xml_declaration=True)
    (OUTPUT/'content-manifest.json').write_text(json.dumps(current,ensure_ascii=False,indent=2),encoding='utf-8')


def load_department_stats():
    if os.environ.get("OFFLINE_BUILD"):
        return {}
    stats = {}
    def fetch(url):
        try:
            with urlopen(url, timeout=6) as response:
                value = json.load(response)
            return value if isinstance(value, dict) and value.get("schemaVersion") == 1 else {}
        except Exception:
            return {}
    archive = fetch("https://portfolio.k-bigdata.kr/data/archive-summary.json")
    keys = ("totalVideos", "graduateVideos", "practiceVideos")
    if all(type(archive.get(k)) is int and archive[k] >= 0 for k in keys) and archive["totalVideos"] == archive["graduateVideos"] + archive["practiceVideos"]:
        stats.update({k: archive[k] for k in keys})
    exhibition = fetch("https://contest.k-bigdata.kr/data/exhibition-summary.json")
    if exhibition.get("year") == 2026 and type(exhibition.get("totalProjects")) is int and exhibition["totalProjects"] >= 0:
        stats["totalProjects"] = exhibition["totalProjects"]
    return stats

def apply_department_stats(page, stats):
    return re.sub(r'(<span data-department-stat="(totalVideos|graduateVideos|practiceVideos|totalProjects)">)(\d+)(</span>)',
                  lambda m: m[1] + str(stats.get(m[2], int(m[3]))) + m[4], page)

def main() -> None:
    data = load_admissions()
    state = state_at()
    posts = load_posts()
    template = Template(TEMPLATE_FILE.read_text(encoding="utf-8"))
    copy_public_files()
    install_full_resolution_ddp_photos()
    install_ddp_event_video()
    assemble_education_video()
    for post in posts:
        target = OUTPUT / "insights" / post["slug"] / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_post(template, posts, post), encoding="utf-8")
    update_home(posts)
    write_archive(posts)
    admission_template=Template((ROOT/'tools/templates/admission.html').read_text(encoding='utf-8'))
    admission_schema=[{'@context':'https://schema.org','@type':'WebPage','name':state['title'],'description':state['seoDescription'],'url':f'{SITE_URL}/admission/2027/','inLanguage':'ko-KR','about':{'@type':'EducationalOrganization','name':DEPARTMENT,'url':f'{SITE_URL}/'}},
        {'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':'학과 홈','item':f'{SITE_URL}/'},{'@type':'ListItem','position':2,'name':'2027 입학안내','item':f'{SITE_URL}/admission/2027/'}]}]
    admission_page=admission_template.safe_substitute(schema=json_script(admission_schema),round_cards=round_cards(data,state),guide_url=html(data['guideUrl']),source_url=html(data['sourceUrl']),apply_url=html(data['applyUrl']),kakao_url=html(data['kakaoUrl']),verified_on=data['verifiedOn'])
    target=OUTPUT/'admission/2027/index.html';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(admission_page,encoding='utf-8')
    snapshot=load_snapshot()
    inject_employment(OUTPUT,snapshot)
    department_stats = load_department_stats()
    for page in OUTPUT.rglob('*.html'):
        if page.name.startswith(('google','naver')):continue
        relative=page.relative_to(OUTPUT).as_posix()
        if relative.startswith('tour/'):
            continue  # Preserve the self-contained 3D app without standard-site HTML rewriting.
        content=page.read_text(encoding='utf-8')
        if relative=='index.html':content=reorder_home(content)
        built = apply_department_stats(enhance_page(content,relative,state,data), department_stats)
        if relative == 'activities/index.html':
            built = sort_activity_archive(built)
        if relative.startswith('activities/'):
            built = normalize_text(built)
            built = enhance_activity_page(built, relative)
        page.write_text(built, encoding='utf-8')
    write_sitemap(posts)
    write_feed(posts)
    # Content hashes retain the real deployed change date; unchanged daily builds do not reset lastmod.
    update_content_lastmod(snapshot)
    print(f"Built {len(posts)} insight pages in {OUTPUT}")


if __name__ == "__main__":
    main()
