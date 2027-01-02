"""Deployment gate for generated HTML, metadata, links, RSS and public data."""
import json
import re
import unittest
import xml.etree.ElementTree as ET
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote
from admission_build import load_admissions, state_at, enhance_page, round_cards
from employment_build import sanitize, FIELDS
from notify_indexnow import urls_from_sitemap
from enforce_student_led_career import is_student_led, strip
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'_site';HOST='https://ai.k-bigdata.kr'
class Page(HTMLParser):
    def __init__(self,text):
        super().__init__();self.tags=[];self.feed(text)
    def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))
    def find(self,tag,attr,value):return [a for t,a in self.tags if t==tag and a.get(attr)==value]
class SiteTests(unittest.TestCase):
    def test_shared_department_statistics(self):
        from build_site import apply_department_stats
        sample = '<span data-department-stat="totalVideos">267</span>'
        self.assertEqual(apply_department_stats(sample, {}), sample)
        self.assertIn('268</span>', apply_department_stats(sample, {"totalVideos":268}))
        for name in ('index.html','projects/index.html','career-portfolio/index.html','admission/2027/index.html'):
            html=(OUT/name).read_text(encoding='utf-8')
            self.assertIn('department-stats.js',html)
            self.assertNotIn('255개 시연영상',html)
        home=(OUT/'index.html').read_text(encoding='utf-8')
        self.assertEqual(home.count('class="student-preview-card"'),3)
        self.assertIn('https://contest.k-bigdata.kr/2026/#projects',home)

    @classmethod
    def setUpClass(cls):
        cls.map=ET.parse(OUT/'sitemap.xml');cls.urls=urls_from_sitemap((OUT/'sitemap.xml').read_bytes())
        cls.pages=[]
        for url in cls.urls:
            path=url.removeprefix(HOST+'/');file=OUT/(path+'index.html' if not Path(path).suffix else path)
            text=file.read_text(encoding='utf-8');cls.pages.append((url,file,text,Page(text)))
    def test_learning_hub_curriculum_and_links(self):
        self.assertIn(HOST+'/learning/', self.urls)
        text=(OUT/'learning/index.html').read_text(encoding='utf-8')
        page=Page(text)
        links=[a for tag,a in page.tags if tag=='a' and 'youtube.com/playlist?list=' in a.get('href','')]
        self.assertEqual([a['href'].split('list=')[1] for a in links],
            ['PLPdRiUG-vSXM', 'PLVJxkIAj7RL8', 'PLXjV56dFUfp8', 'PLBO9XdyJ02Cw', 'PLL306DLS6La8', 'PLJF6mCuyulf4', 'PLTwteZH-3ioI'])
        self.assertTrue(all(a.get('target')=='_blank' and 'noopener' in a.get('rel','') for a in links))
        self.assertEqual(text.count('class="course-card"'),7)
        self.assertEqual(re.findall(r'<span>(\d+)강</span>',text),['20','20','20','20','20','20','15'])
        self.assertIn('135</strong>강',text)
        self.assertIn('7</strong>개 과정',text)
        structured=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',text,re.S).group(1))['mainEntity']
        self.assertEqual(structured['numberOfItems'],7)
        self.assertEqual([item['position'] for item in structured['itemListElement']],list(range(1,8)))
        self.assertEqual([item['url'] for item in structured['itemListElement']],[a['href'] for a in links])
        self.assertEqual([item['name'] for item in structured['itemListElement']],
            ['컴퓨터와 코딩 첫걸음 20강','처음 배우는 자바(Java) 20강','처음 배우는 C언어 20강',
             'C언어 코드 실행 따라잡기 20강','처음 배우는 자료구조 20강','처음 배우는 SQL 20강','리눅스·VMware 첫걸음 15강'])
        self.assertEqual([item['name'] for item in structured['itemListElement']],re.findall(r'<h3 id="course-[^"]+">([^<]+)</h3>',text))
        self.assertEqual(page.find('meta','property','og:image')[0]['content'],HOST+'/assets/promo/og-learning.png')
        self.assertEqual(len([a for t,a in page.tags if t=='img' and a.get('src','').startswith('/assets/promo/learning/')]),7)
        for path in ('index.html','admission/2027/index.html'):
            source=(OUT/path).read_text(encoding='utf-8')
            self.assertIn('7개 과정 135강',source)
            self.assertRegex(source,r'class="java-prelearning-action" href="/learning/"')

    def test_admissions_and_date_generated_seo(self):
        data=load_admissions()
        cases=[('2026-10-02T00:00:00+09:00','수시2차','upcoming'),('2026-11-11T00:00:00+09:00','수시2차','open'),('2026-11-28T00:00:00+09:00','정시모집','upcoming'),('2027-01-04T00:00:00+09:00','정시모집','open'),('2027-01-23T00:00:00+09:00','정규모집 종료','closed')]
        source=(ROOT/'index.html').read_text(encoding='utf-8')
        for instant,name,phase in cases:
            state=state_at(instant);self.assertEqual(state['phase'],phase)
            page=enhance_page(source,'index.html',state,data)
            self.assertIn(name,Page(page).find('meta','name','description')[0]['content'])
            self.assertIn(name,re.search(r'<title>(.*?)</title>',page)[1])
            self.assertNotIn('og-share-2027-susi1.png',page)
            self.assertIn(state['announcement'],page)
        self.assertEqual(len(data['rounds']),3)
    def test_unfinished_tour_hidden_from_public_navigation(self):
        """Keep the tour available directly without advertising it in the shared menu."""
        for url, file, text, page in self.pages:
            if file.relative_to(OUT).as_posix().startswith('tour/'):
                continue
            for menu in re.findall(r'<nav class="main-nav"[^>]*>.*?</nav>', text, re.S):
                self.assertNotIn('href="/tour/', menu, url)
                self.assertNotIn('3D 학과 투어', menu, url)
                self.assertIn('href="/admission/2027/"', menu, url)
        self.assertTrue((OUT/'tour/index.html').is_file())

    def test_mobile_landing_analytics_loader(self):
        """Both entry pages queue events before the external GA4 script loads."""
        loader=(OUT/'analytics-loader.js').read_text(encoding='utf-8')
        self.assertIn('pointerdown',loader)
        self.assertIn('keydown',loader)
        self.assertIn('setTimeout(start',loader)
        for route in ('index.html','admission/2027/index.html'):
            html=(OUT/route).read_text(encoding='utf-8')
            self.assertEqual(html.count('<script defer src="/analytics-loader.js"></script>'),1)
            self.assertNotIn('<script async src="https://www.googletagmanager.com/gtag/js',html)
            self.assertIn('analytics.js',html)
            self.assertIn('admission.js',html)

    def test_admission_breadcrumb_single_row_mobile(self):
        """Prevent the 44px home link from vertically displacing the path."""
        page=(OUT/'admission/2027/index.html').read_text(encoding='utf-8')
        guide=(OUT/'guide.css').read_text(encoding='utf-8')
        self.assertIn('<nav class="breadcrumb" aria-label="현재 위치">',page)
        self.assertIn('<a href="/">학과 홈</a><span>/</span><span>2027 입학안내</span>',page)
        self.assertRegex(guide, r'\.breadcrumb\s*\{[^}]*flex-wrap:\s*nowrap;')
        self.assertRegex(guide, r'\.breadcrumb\s*\{[^}]*align-items:\s*center;')
        self.assertRegex(guide, r'\.breadcrumb\s*>\s*a,\s*\.breadcrumb\s*>\s*span\s*\{[^}]*min-height:\s*44px;')

    def test_admission_copy_does_not_expose_enrollment_shortfalls(self):
        for path in ('index.html', 'admission/2027/index.html'):
            content=(OUT/path).read_text(encoding='utf-8')
            for phrase in ('수시1차 등록 미달', '등록 미달 반영', '미충원', '모집 저조'):
                self.assertNotIn(phrase, content, f'{path}: {phrase}')
        self.assertIn('11명', (OUT/'admission/2027/index.html').read_text(encoding='utf-8'))
    def test_all_required_urls_and_no_duplicates(self):
        for path in ('','tour/','admission/2027/','projects/','employment/','ai-software/','data-analysis/','backend-software/','seoul-it-college/','career-portfolio/','insights/','activities/','activities/social-data-career-trends/','activities/gangseo-job-fair-2026/','activities/project-presentation-2026/','activities/agencypro-sql-tuning-2026/','activities/agencypro-seo-jung-ik-lecture-2026/'):
            self.assertIn(HOST+'/'+path,self.urls)
        self.assertEqual(len(self.urls),len(set(self.urls)))
        for entry in self.map.getroot():self.assertRegex(entry.find('{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod').text,r'^\d{4}-\d{2}-\d{2}$')
    def test_metadata_and_schema(self):
        titles=[];descriptions=[]
        for url,file,text,page in self.pages:
            with self.subTest(url=url):
                title=re.search(r'<title>(.*?)</title>',text,re.S);self.assertIsNotNone(title);self.assertTrue(title[1].strip());titles.append(title[1])
                descriptions.append(page.find('meta','name','description')[0]['content'])
                self.assertEqual(page.find('link','rel','canonical')[0]['href'],url)
                self.assertNotIn('noindex',page.find('meta','name','robots')[0]['content'])
                self.assertEqual(len([t for t,a in page.tags if t=='h1']),1)
                for prop in ('og:image','og:title','og:description'):
                    self.assertTrue(page.find('meta','property',prop)[0]['content'])
                for prop in ('twitter:title','twitter:description','twitter:image'):self.assertTrue(page.find('meta','name',prop)[0]['content'])
                image=page.find('meta','property','og:image')[0]['content'];self.assertTrue((OUT/image.removeprefix(HOST+'/')).is_file())
                self.assertNotIn('og-share-2027-susi1.png',text)
                for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>',text,re.S):
                    value=json.loads(raw);self.assertTrue(value)
                    for schema in (value if isinstance(value,list) else [value]):
                        self.assertTrue(schema.get('@type'));self.assertEqual(schema['@context'],'https://schema.org')
                        if schema['@type']=='FAQPage':
                            self.assertEqual(len(schema['mainEntity']),len([t for t,a in page.tags if t=='details']))
                            for item in schema['mainEntity']:
                                self.assertTrue(item['name']);self.assertTrue(item['acceptedAnswer']['text'])
        self.assertEqual(len(titles),len(set(titles)));self.assertEqual(len(descriptions),len(set(descriptions)))
    def test_internal_links_assets_and_anchors(self):
        for url,file,text,page in self.pages:
            for tag,attrs in page.tags:
                value=attrs.get('href') if tag in ('a','link') else attrs.get('src') if tag in ('img','script') else None
                if not value:continue
                parsed=urlparse(unescape(value))
                if parsed.scheme in ('tel','mailto'):continue
                if parsed.netloc and parsed.netloc!='ai.k-bigdata.kr':
                    self.assertEqual(parsed.scheme,'https');continue
                path=unquote(parsed.path)
                target=OUT/path.lstrip('/') if path.startswith('/') or parsed.netloc else file.parent/path
                if not path:target=file
                if target.is_dir():target=target/'index.html'
                with self.subTest(url=url,link=value):
                    self.assertTrue(target.is_file(),str(target))
                    if parsed.fragment and target.suffix=='.html':self.assertIn(f'id="{parsed.fragment}"',target.read_text(encoding='utf-8'))
    def test_optional_campus_film(self):
        """The representative film has stable layout and a readable fallback."""
        home=(OUT/'index.html').read_text(encoding='utf-8')
        ids=['id="major"','id="campus-film"','id="roadmap"','id="projects"',
             'id="outcomes"','id="activities"','id="admission"']
        self.assertEqual([home.index(i) for i in ids],sorted(home.index(i) for i in ids))
        self.assertIn('DEPARTMENT INTRODUCTION · 2 MIN 50 SEC',home)
        self.assertIn('우리 학과를 영상으로 만나보세요.',home)
        self.assertIn('id="campus-film-title"',home)
        self.assertIn('campus-film.js',home)
        film=re.search(r'<section class="section campus-film-section".*?</section>',home,re.S)
        self.assertIsNotNone(film)
        self.assertNotIn(' hidden>',film[0])
        self.assertIn('controls playsinline preload="none"',film[0])
        self.assertNotIn(' autoplay',film[0])
        self.assertIn('/assets/media/department-campus-cover.webp',film[0])
        self.assertIn('<source src="/assets/media/department-campus-a-v11.mp4" type="video/mp4" />',film[0])
        self.assertIn('class="campus-film-play"',film[0])
        self.assertIn('href="#roadmap"',film[0])
        self.assertIn('href="/admission/2027/"',film[0])
        script=(OUT/'campus-film.js').read_text(encoding='utf-8')
        self.assertNotIn("method: 'HEAD'",script)
        self.assertIn("player.preload = 'none'",script)
        self.assertIn("department_video_play",script)
        self.assertIn("department_video_complete",script)
        movie=OUT/'assets/media/department-campus-a-v11.mp4'
        if movie.is_file():
            self.assertGreater(movie.stat().st_size, 1_000_000)
            with movie.open('rb') as media:
                self.assertEqual(media.read(8)[4:8], b'ftyp')

    def test_feed_xml_and_body(self):
        rss=ET.parse(OUT/'feed.xml');items=rss.findall('./channel/item');self.assertTrue(items)
        for item in items:
            for key in ('title','link','guid','pubDate','description','source'):self.assertTrue(item.find(key).text)
            self.assertIn('<p>',item.find('description').text);self.assertGreater(len(item.find('description').text),500)
            self.assertEqual(item.find('guid').get('isPermaLink'),'true')
            self.assertTrue(item.find('source').get('url').startswith('https://'))
    def test_employment_allowlist_and_fallback(self):
        raw={'graduation_year':'2025','company':'회사','job':'개발','email':'private@example.com','PIN':'1234','alumni_id':'secret','masked_name':'김○○'}
        cleaned=sanitize([raw]);self.assertEqual(set(cleaned[0]),FIELDS)
        self.assertNotIn('private',json.dumps(cleaned));self.assertEqual(sanitize([dict(raw,job='010-1234-5678')]),[])
        page=(OUT/'employment/index.html').read_text(encoding='utf-8')
        records=json.loads(re.search(r'<script id="employment-fallback" type="application/json">(.*?)</script>',page,re.S)[1])
        self.assertTrue(records);self.assertTrue(all(set(row)==FIELDS for row in records))
        self.assertIn('employment-card',page);self.assertNotIn('취업현황을 불러오는 중입니다.',page)
        self.assertIn('employment-mini-card',(OUT/'index.html').read_text(encoding='utf-8'))
    def test_verification_and_robots(self):
        self.assertEqual((OUT/'robots.txt').read_text(encoding='utf-8'),(ROOT/'robots.txt').read_text(encoding='utf-8'))
        for file in [*ROOT.glob('google*.html'),*ROOT.glob('naver*.html')]:self.assertEqual(file.read_bytes(),(OUT/file.name).read_bytes())
    def test_images_1200_630(self):
        import struct
        for name in ('og-department.png','og-admission-2027-susi2.png','og-admission-2027-regular.png','og-insights.png','og-projects.png','og-employment.png'):
            self.assertEqual(struct.unpack('>II',(OUT/'assets/promo'/name).read_bytes()[16:24]),(1200,630))
    def test_activity_department_name_consistency(self):
        """All published activity articles use the current official department name."""
        legacy=('빅데이터소프트웨어과', '빅데이터과', '데이터분석과')
        count=0
        for url,file,html,_page in self.pages:
            if '/activities/' not in url:
                continue
            count+=1
            for old in legacy:
                with self.subTest(page=url,old_name=old):
                    self.assertNotIn(old,html)
        self.assertGreaterEqual(count,285)

    def test_activity_cards_newest_first_and_schema_consistent(self):
        """All active activity cards are sorted across the entire pagination range."""
        source=(OUT/'activities/index.html').read_text(encoding='utf-8')
        cards=re.findall(r'<article class="activity-card">.*?</article>',source,re.S)
        source_archive=(ROOT/'activities/index.html').read_text(encoding='utf-8')
        source_cards=re.findall(r'<article class="activity-card">.*?</article>',source_archive,re.S)
        self.assertEqual(len(cards),len(source_cards))
        self.assertGreaterEqual(len(cards),285)
        dates=[re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})"',c)[1] for c in cards]
        self.assertEqual(dates,sorted(dates,reverse=True))
        urls=[re.search(r'<h3><a href="(/activities/[^"]+/)"',c)[1] for c in cards]
        self.assertEqual(len(urls),len(set(urls)))
        # Future activity posts may legitimately be newer than the original October entries.
        self.assertGreaterEqual(dates[0], '2026-10-28')
        # Do not pin the first card to a specific article: newly published same-day
        # articles are valid newest-first entries when their dates match.
        self.assertIn('/activities/agencypro-seo-jung-ik-lecture-2026/', urls)
        self.assertIn('/activities/career-matching-day-2026/', urls)
        self.assertEqual(dates[-1],'2016-10-31')
        script=re.search(r'<script type="application/ld\+json">(.*?)</script>',source,re.S)
        self.assertIsNotNone(script)
        schema=json.loads(script[1])
        items=schema['mainEntity']['itemListElement']
        self.assertEqual([x['position'] for x in items],list(range(1,len(cards)+1)))
        self.assertEqual([x['url'] for x in items],[HOST+x for x in urls])
        self.assertIn('2016–2026',source)

    def test_indexnow_empty_and_invalid(self):
        for xml in (b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>',b'not XML'):
            with self.assertRaises((ValueError,ET.ParseError)):urls_from_sitemap(xml)

class ActivityPromotionTests(unittest.TestCase):
    """Editorial, preservation, semantic markup and archive regression gate."""

    @classmethod
    def setUpClass(cls):
        cls.index = (OUT/'activities/index.html').read_text(encoding='utf-8')
        cls.cards = re.findall(r'<article class="activity-card">.*?</article>',cls.index,re.S)
        cls.source_index = (ROOT/'activities/index.html').read_text(encoding='utf-8')
        cls.source_cards = re.findall(r'<article class="activity-card">.*?</article>',cls.source_index,re.S)

    def test_all_urls_dates_media_preserved(self):
        self.assertEqual(len(self.cards),len(self.source_cards))
        self.assertGreaterEqual(len(self.cards),285)
        def indexed(cards):
            return {re.search(r'<h3><a href="/activities/([^/]+)/"',c).group(1):c for c in cards}
        before,after = indexed(self.source_cards),indexed(self.cards)
        self.assertEqual(set(before),set(after))
        self.assertNotIn('kopo-738806/',self.index)
        self.assertNotIn('kopo-707036/',self.index)
        for slug in before:
            with self.subTest(slug=slug):
                src = before[slug]
                dst = after[slug]
                self.assertEqual(re.search(r'<time datetime="([^"]+)"',src).group(1),
                                 re.search(r'<time datetime="([^"]+)"',dst).group(1))
                self.assertEqual(re.findall(r'<img\b[^>]*\bsrc="([^"]+)"',src),
                                 re.findall(r'<img\b[^>]*\bsrc="([^"]+)"',dst))
                self.assertTrue((OUT/'activities'/slug/'index.html').is_file())

    def test_main_promotional_gallery_and_source_titles(self):
        self.assertIn('class="activity-featured"',self.index)
        self.assertEqual(self.index.count('class="activity-feature-card"'),3)
        self.assertIn('현장에서 배우고,',self.index)
        self.assertIn('전체 학과 활동',self.index)
        self.assertEqual(len(re.findall(r'alt="학과 활동 현장 사진"',self.index)),0)
        recent = sum(re.search(r'<time datetime="(\d{4})-',c).group(1) in ('2025','2026') for c in self.cards)
        source_recent = sum(re.search(r'<time datetime="(\d{4})-',c).group(1) in ('2025','2026') for c in self.source_cards)
        self.assertEqual(recent,source_recent)
        for title in ('새싹 해커톤 대상','엔씨IDS 재직 졸업생','AI와 클라우드 교육환경'):
            self.assertIn(title,self.index)

    def test_details_have_contextual_navigation_and_consistent_claims(self):
        related = 0
        facts = 0
        for card in self.cards:
            slug = re.search(r'<h3><a href="/activities/([^/]+)/"',card).group(1)
            built = (OUT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            raw = (ROOT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            with self.subTest(slug=slug):
                self.assertEqual(
                    re.findall(r'<img\b[^>]*\bsrc="([^"]+)"',raw),
                    re.findall(r'<img\b[^>]*\bsrc="([^"]+)"',built),
                    'original gallery and photo src must not change')
                self.assertNotIn('alt="학과 활동 현장 사진"',built)
                self.assertIn('href="https://ai.k-bigdata.kr/activities/'+slug+'/"',built)
                self.assertTrue(re.search(r'<h1>.+?</h1>',built,re.S))
                if 'class="activity-related"' in built:
                    related += 1
                if 'class="activity-story-facts"' in built:
                    facts += 1
        self.assertGreaterEqual(related,270)
        self.assertGreaterEqual(facts,50)

    def test_all_activity_headlines_follow_single_editorial_punctuation_style(self):
        bad = re.compile(r'[·•・—–―“”‘’「」『』【】\[\]!?★☆✅✓📌🎉]')
        for card in self.cards:
            slug = re.search(r'<h3><a href="/activities/([^/]+)/"',card).group(1)
            title = unescape(re.search(r'<h3><a href="[^"]+">(.*?)</a></h3>',card,re.S).group(1))
            story = (OUT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            with self.subTest(slug=slug):
                self.assertNotRegex(title,bad,'Titles should use words and commas, preserving technical names')
                self.assertEqual(title,unescape(re.search(r'<h1>(.*?)</h1>',story,re.S).group(1)))
                self.assertIn(title,unescape(re.search(r'<title>(.*?)</title>',story,re.S).group(1)))
                self.assertTrue(14 <= len(title) <= 120)

    def test_enriched_article_content_is_source_grounded(self):
        # Keep the published-site CI self-contained: no optional bs4 package.
        enriched = 0
        for card in self.cards:
            slug = re.search(r'<h3><a href="/activities/([^/]+)/"',card).group(1)
            page = (OUT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            with self.subTest(slug=slug):
                match = re.search(
                    r'<div class="activity-content">(.*?)<div class="activity-cta">',
                    page, re.S)
                self.assertIsNotNone(match)
                content = match.group(1)
                plain = unescape(re.sub(r'<[^>]+>', ' ',content)).strip()
                self.assertGreater(len(plain),45)
                notes = re.findall(
                    r'class="activity-editorial-(?:explainer|context)"',content)
                if notes:
                    enriched += 1
                    self.assertTrue(
                        '활동에 등장한 기술 이해하기' in content or '전공과 진로의 연결' in content)
        self.assertGreaterEqual(enriched,10)

    def test_activity_footer_matches_homepage_on_archive_and_details(self):
        homepage = (OUT/'index.html').read_text(encoding='utf-8')
        expected = re.search(r'<footer class="site-footer">.*?</footer>',homepage,re.S)
        self.assertIsNotNone(expected)
        self.assertIn('href="/privacy.html"',expected.group(0))
        self.assertIn('class="container footer-inner"',expected.group(0))
        self.assertIn('class="footer-links"',expected.group(0))
        for slug in [None] + [
            re.search(r'<h3><a href="/activities/([^/]+)/"',card).group(1)
            for card in self.cards
        ]:
            file = OUT/'activities/index.html' if slug is None else OUT/'activities'/slug/'index.html'
            content = file.read_text(encoding='utf-8')
            with self.subTest(page=slug or 'archive'):
                footer = re.search(r'<footer class="site-footer">.*?</footer>',content,re.S)
                self.assertIsNotNone(footer)
                self.assertEqual(footer.group(0),expected.group(0))
                self.assertNotIn('class="article-footer',content)

    def test_activity_sharing_uses_each_story_photo_and_introduction(self):
        for card in self.cards:
            slug = re.search(r'<h3><a href="/activities/([^/]+)/"',card).group(1)
            raw = (ROOT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            built = (OUT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            source_page, page = Page(raw), Page(built)
            with self.subTest(slug=slug):
                expected = source_page.find('meta','property','og:image')[0]['content']
                self.assertEqual(page.find('meta','property','og:image')[0]['content'],expected)
                self.assertEqual(page.find('meta','name','twitter:image')[0]['content'],expected)
                lead = unescape(re.search(r'<p class="activity-lead">(.*?)</p>',raw,re.S)[1])
                self.assertEqual(page.find('meta','name','description')[0]['content'],lead)
                self.assertEqual(page.find('meta','property','og:description')[0]['content'],lead)

    def test_activity_navigation_has_one_group_of_next_steps(self):
        self.assertIn('href="#activity-archive"',self.index)
        self.assertIn('id="activity-archive"',self.index)
        for card in self.cards:
            slug = re.search(r'<h3><a href="/activities/([^/]+)/"',card).group(1)
            page = (OUT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            with self.subTest(slug=slug):
                self.assertEqual(page.count('class="activity-cta"'),1)
                self.assertNotIn('class="journey-links"',page)
                links = re.search(r'<div class="activity-cta-links">(.*?)</div>',page,re.S)[1]
                for path in ('/projects/','/employment/','/admission/2027/'):
                    self.assertIn('href="'+path+'"',links)

    def test_mobile_activity_pagination_stays_on_one_row(self):
        script = (OUT/'activity-pagination.js').read_text(encoding='utf-8')
        css = (OUT/'activities.css').read_text(encoding='utf-8')
        self.assertIn("matchMedia('(max-width: 640px)')",script)
        self.assertIn('const PAGE_SIZE=12',script)
        self.assertIn('grid.replaceChildren(',script)
        self.assertIn('archive-static-pagination',script)
        self.assertIn('.activity-page-buttons{display:flex;align-items:center;justify-content:center;flex-wrap:nowrap',css)
        self.assertIn('overflow-x:auto',css)
        self.assertIn('body.activity-page{padding-bottom:0}',css)
        self.assertIn('.archive-page-links',css)

    def test_activity_narratives_have_substance_without_repeated_coaching(self):
        # Check source narratives so navigation/related links cannot hide a
        # nearly empty article. No article is required to carry career advice.
        stale = (
            '수상 결과와 함께 작품의 문제 정의',
            '산업 현장 사례는 교과목에서 배우는 기술',
            '학과 행사는 학생들의 교류와 공동 활동',
            '멘토링 활동은 선후배 경험 공유',
            '단순한 기술 설명을 넘어 직접 데이터를 다루거나',
            '교원 연수의 실습 도구와 학습 주제',
            '지역사회 활동은 기술적 지식뿐 아니라',
            '프로젝트에서는 구현 결과뿐 아니라 요구사항',
        )
        for card in self.cards:
            slug = re.search(r'<h3><a href="/activities/([^/]+)/"', card).group(1)
            page = (ROOT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            content = re.search(r'<div class="activity-content">(.*?)<div class="activity-cta">',page,re.S)[1]
            value = re.sub(r'\s+',' ',unescape(re.sub(r'<[^>]+>',' ',content))).strip()
            with self.subTest(slug=slug):
                self.assertGreaterEqual(len(value),250,'Article needs a substantive narrative')
                for generic in stale:
                    self.assertNotIn(generic, value)

    def test_career_sections_only_for_student_led_activities(self):
        for card in self.cards:
            slug = re.search(r'<h3><a href="/activities/([^/]+)/"',card).group(1)
            category = strip(re.search(r'<div class="activity-card-meta"><span>(.*?)</span>',card,re.S).group(1))
            title = strip(re.search(r'<h3><a[^>]+>(.*?)</a>',card,re.S).group(1))
            summary = strip(re.search(r'</h3><p>(.*?)</p>',card,re.S).group(1))
            page = (OUT/'activities'/slug/'index.html').read_text(encoding='utf-8')
            narrative = re.search(r'<div class="activity-content">(.*?)<div class="activity-cta">',page,re.S)
            self.assertIsNotNone(narrative)
            event = re.split(r'<section class="activity-editorial-', narrative.group(1))[0]
            permitted = is_student_led(slug,category,title,summary,strip(event))
            with self.subTest(slug=slug):
                if not permitted:
                    self.assertNotIn('전공과 진로의 연결',page)
        self.assertNotIn('kopo-591399/',self.index)
        self.assertNotIn('kopo-591393/',self.index)
        faculty = (OUT/'activities/kopo-770073/index.html').read_text(encoding='utf-8')
        self.assertNotIn('전공과 진로의 연결',faculty)

    def test_career_copy_keeps_awards_distinct_from_hiring_promises(self):
        award = (OUT/'activities'/'sesac-hackathon-grand-prize-2025'/'index.html').read_text(encoding='utf-8')
        teacher = (OUT/'activities'/'teacher-ai-llm-workshop-2026'/'index.html').read_text(encoding='utf-8')
        employer = (OUT/'activities'/'kopo-777680'/'index.html').read_text(encoding='utf-8')
        self.assertIn('서울시 대상',award)
        self.assertIn('AI 기반 서비스',award)
        self.assertNotIn('전공과 진로의 연결',teacher)
        self.assertNotIn('전공과 진로의 연결',employer)
        self.assertNotIn('취업 보장',award)
        self.assertNotIn('전원 취업',award)

    def test_filters_are_keyboard_accessible_and_have_real_content(self):
        script = (OUT/'activity-pagination.js').read_text(encoding='utf-8')
        stylesheet = (OUT/'activities.css').read_text(encoding='utf-8')
        for token in ('type="search"','<span>연도</span>','<span>분야</span>',
                      'aria-live','activity-index.json','const PAGE_SIZE=12',
                      'grid.replaceChildren(', 'document.createElement'):
            self.assertIn(token,script)
        for rule in ('.activity-toolbar','.activity-featured-grid',
                     '.activity-related','.archive-page-links'):
            self.assertIn(rule,stylesheet)

if __name__=='__main__':unittest.main()
