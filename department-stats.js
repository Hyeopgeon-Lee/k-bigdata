/* Counts share the same public data as the two linked departmental sites. */
(() => {
  const apply = (field,value) => {
    if (!Number.isSafeInteger(value) || value < 0) return;
    document.querySelectorAll(`[data-department-stat="${field}"]`).forEach(el=>{el.textContent=String(value);});
  };
  const get = async (url, process) => {
    try {
      const response = await fetch(url,{credentials:"omit",cache:"no-cache",signal:AbortSignal.timeout(6000)});
      if (!response.ok) return;
      const data=await response.json();
      if (data.schemaVersion===1) process(data);
    } catch (_) { /* Keep the verified static snapshot if offline or unavailable. */ }
  };
  get("https://portfolio.k-bigdata.kr/data/archive-summary.json", data=>{
    if (Number.isSafeInteger(data.graduateVideos) && data.graduateVideos>=0 &&
        Number.isSafeInteger(data.practiceVideos) && data.practiceVideos>=0 &&
        data.totalVideos===data.graduateVideos+data.practiceVideos) {
      apply("totalVideos",data.totalVideos); apply("graduateVideos",data.graduateVideos);
      apply("practiceVideos",data.practiceVideos);
    }
  });
  get("https://contest.k-bigdata.kr/data/exhibition-summary.json", data=>{
    if(data.year===2026) apply("totalProjects",data.totalProjects);
  });
})();
