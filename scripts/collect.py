#!/usr/bin/env python3
"""沙田睇樓平台 — 數據收集程式
收集：中原 CCL、差估署指數、土地註冊處登記、HKMA HIBOR、
     美聯 / 中原 / 利嘉閣 放盤（API），輸出 site/data/*.json
28Hse / House730 由 parse_portals.py 另行處理。
"""
import json, html, re, subprocess, time, datetime as dt, csv, io, os, sys, urllib.parse as up
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "site", "data")
os.makedirs(OUT, exist_ok=True)
CACHE = os.path.join(ROOT, "data")
os.makedirs(CACHE, exist_ok=True)
PUBF = os.path.join(CACHE, "midland_first_pub.json")
PUBCACHE = json.load(open(PUBF)) if os.path.exists(PUBF) else {}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"

ESTATES = [
  # id, 名稱, 片區, 美聯 ID, 中原 code, 利嘉閣 alias, 28Hse c-id, House730 id, 世紀21奇豐屋苑 ID
  dict(id="wai-king", name="蔚景園", area="沙田市中心", mid="E00490", cen="2-XSSZZHNRHT", ric="蔚景園-estate-沙田-hma-hk", h28=None, h730=25940, c21=96),
  dict(id="shatin-centre", name="沙田中心", area="沙田市中心", mid="E00316", cen="2-XSDTIHLYHT", ric="沙田中心-estate-沙田-hma-hk", h28=4086, h730=26026, c21=4),
  dict(id="riverside", name="河畔花園", area="沙田市中心", mid="E00422", cen="2-GYYYPPGOPS", ric="河畔花園-estate-沙田-hma-hk", h28=None, h730=25964, c21=3),
  dict(id="lucky-plaza", name="好運中心", area="沙田市中心", mid="E00276", cen="2-XSHHIHLXHT", ric="好運中心-estate-沙田-hma-hk", h28=None, h730=26025, c21=5),
  dict(id="wai-wah", name="偉華中心", area="沙田市中心", mid="E00489", cen="2-XSSZZHNSHT", ric="偉華中心-estate-沙田-hma-hk", h28=None, h730=25942, c21=119),
  dict(id="garden-city", name="花園城", area="沙田市中心", mid="E00320", cen="3-XSIXZHNEHT", ric="花園城-bigest-沙田-hma-hk", h28=4118, h730=25949, c21=101),
  dict(id="hilton", name="希爾頓中心", area="沙田市中心", mid="E00467", cen="2-XSSZZHNVHT", ric="希爾頓中心-estate-沙田-hma-hk", h28=None, h730=25941, c21=42),
  dict(id="belair", name="富豪花園", area="沙田市中心", mid="E00001", cen="2-GYEWPPGXPS", ric="富豪花園-estate-沙田-hma-hk", h28=None, h730=25965, c21=9),
  dict(id="shatin-plaza", name="沙田廣場", area="沙田市中心", mid="E00491", cen="2-XSSZZHNOHT", ric="沙田廣場-estate-沙田-hma-hk", h28=4099, h730=25943, c21=100),
  dict(id="tsui-lai", name="翠麗花園", area="沙田市中心", mid="E00424", cen="2-GYEAWPWXPS", ric="翠麗花園-estate-沙田-hma-hk", h28=4125, h730=26029, c21=35),
  dict(id="tin-yuen", name="田園閣", area="沙田市中心", mid="E00608", cen="2-XSDNZHNYHT", ric="田園閣-estate-沙田-hma-hk", h28=4115, h730=25947, c21=36),
  dict(id="city-one", name="沙田第一城", area="第一城 / 石門", mid="E00012", cen="3-XSHNIHSXHT", ric="沙田第一城-bigest-沙田第一城-hma-hk", h28=4080, h730=None, c21=1),
  dict(id="pictorial", name="碧濤花園", area="第一城 / 石門", mid="E00302", cen="3-XSLSTHZEHT", ric="碧濤花園-bigest-石門-hma-hk", h28=None, h730=25934, c21=88),
  dict(id="garden-vista", name="翠湖花園", area="第一城 / 石門", mid="E00492", cen="3-XSISTHZYHT", ric="翠湖花園-bigest-石門-hma-hk", h28=None, h730=25931, c21=32),
  dict(id="bayshore", name="濱景花園", area="第一城 / 石門", mid="E00014", cen="2-XSXSTHZJHT", ric="濱景花園-estate-石門-hma-hk", h28=None, h730=25930, c21=91),
  dict(id="park-belvedere", name="海柏花園", area="馬鞍山", mid="E00002", cen="2-DFRRURJVRV", ric="海柏花園-estate-馬鞍山-hma-hk", c21=707),
  dict(id="mos-centre", name="馬鞍山中心", area="馬鞍山", mid="E00066", cen="2-XSSHIHXHHN", ric="馬鞍山中心-estate-馬鞍山-hma-hk", c21=721),
  dict(id="sunshine-city", name="新港城", area="馬鞍山", mid="E00007", cen="3-XSHNIHZXHN", ric="新港城-bigest-馬鞍山-hma-hk", c21=701),
  dict(id="waterside", name="雅濤居", area="馬鞍山", mid="E11318", cen="2-GYPEWPSYPB", ric="雅濤居-estate-馬鞍山-hma-hk", c21=732),
  # 海濤居係新港城第5期：各代理都歸入新港城，由新港城放盤分拆出嚟（唔另外讀取）
  dict(id="ocean-view", name="海濤居", area="馬鞍山", parent="sunshine-city", mid="E00007", c21=731,
       meta=dict(op_date="1996年09月", total_flats="616", no_of_blocks="4", address="西沙路628號")),
  # 大圍：世紀21 屋苑編號由 c21_seed（該屋苑嘅放盤編號）喺香港電腦自動搵出（可能分期）
  dict(id="lions-garden", name="金獅花園", area="大圍", mid="E00004", cen="3-DFDJURSYRV", ric="金獅花園-bigest-大圍-hma-hk", c21=["金獅花園-第02期-e-11119"], c21_seed=["Z0130463", "Z893285", "A0136694"]),
  dict(id="the-riverpark", name="溱岸8號", area="大圍", mid="E000013978", cen="2-DBPPWPPAPW", ric="溱岸8號-estate-大圍-hma-hk", c21_seed=["R0104458"]),
  dict(id="jubilee-garden", name="金禧花園", area="大圍", mid="E00486", cen="2-GYBGWPPXPS", ric="金禧花園-estate-大圍-hma-hk", c21_seed=["R0097082", "Z0137813"]),
  dict(id="garden-rivera", name="雲疊花園", area="大圍", mid="E00154", cen="2-DFDVURVSRV", ric="雲疊花園-estate-大圍-hma-hk", c21_seed=["Z895911", "J0134849"]),
  dict(id="grandway-garden", name="富嘉花園", area="大圍", mid="E00854", cen="2-DFVRQRCXRO", ric="富嘉花園-estate-大圍-hma-hk", c21_seed=["Z0132811", "G873715"]),
  dict(id="the-met-acappella", name="薈蕎", area="大圍", mid="E000016104", cen="2-DBSPWPPAPK", ric="薈蕎-estate-大圍-hma-hk", c21_seed=["Z0082646", "Z0082812"]),
  dict(id="the-amber", name="珀玥", area="大圍", mid="E000016526", cen="2-GYPPWWPJWK", ric="珀玥-single-大圍-hma-hk", c21_seed=["A0104881", "Q0100348"]),
]
CHILD = {e["parent"]: e for e in ESTATES if e.get("parent")}


def is_child(x):
  """新港城放盤係咪屬海濤居（第5期）：海濤居座數係數字，新港城1–4期係英文字母"""
  t = " ".join(str(x.get(k) or "") for k in ("phase", "bldg", "est"))
  return "海濤居" in t or "5期" in t or bool(re.fullmatch(r"\s*\d+座\s*", str(x.get("bldg") or "")))


def curl(url, headers=None, data=None, method=None, timeout=40, retries=3):
  cmd = ["curl", "-s", "-L", "-m", str(timeout), "-A", UA]
  for k, v in (headers or {}).items():
    cmd += ["-H", f"{k}: {v}"]
  if data is not None:
    cmd += ["-X", method or "POST", "-H", "Content-Type: application/json", "-d", json.dumps(data)]
  cmd.append(url)
  for i in range(retries):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode == 0 and r.stdout:
      return r.stdout.decode("utf-8", "ignore")
    time.sleep(2 + i * 3)
  return ""


def jget(url, **kw):
  t = curl(url, **kw)
  try:
    return json.loads(t)
  except Exception:
    return None


def load_old(name):
  try:
    return json.load(open(os.path.join(OUT, name), encoding="utf-8"))
  except Exception:
    return None


def save(name, obj):
  with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
    json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
  print("saved", name)


# ---------------- 市場指標 ----------------
def market():
  m = {"generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="minutes")}
  # CCL
  ccl = jget("https://hk.centanet.com/CCI/api/Index/CCL")
  chart = jget("https://hk.centanet.com/CCI/api/Index/CCLChart")
  if ccl:
    m["ccl_latest"] = {k: ccl[k] for k in ("ccl", "hk", "kln", "nte", "ntw", "big", "normal", "estate") if k in ccl}
    m["ccl_latest"]["dateRange"] = ccl.get("dateRange")
  if chart:
    rd = chart["rawData"]
    rows = []
    for i, t in enumerate(rd["times"]):
      if rd["ccl"][i] is None:
        continue
      if t < "2019-01-01":
        continue
      rows.append([t, rd["ccl"][i], rd["cclNTE"][i], rd["cclKLN"][i], rd["cclHK"][i], rd["cclNTW"][i]])
    m["ccl_weekly"] = rows
  # RVD
  def rvd(code):
    t = curl(f"https://www.rvd.gov.hk/datagovhk/{code}.csv")
    rd = list(csv.reader(io.StringIO(t.lstrip("\ufeff"))))
    hdr = rd[1]
    out = []
    for r in rd[2:]:
      if not r or not re.match(r"\d\d-\d{4}", r[0]):
        continue
      mm, yy = r[0].split("-")
      if int(yy) < 2015:
        continue
      out.append(dict(zip(hdr, r)) | {"ym": f"{yy}-{mm}"})
    return out
  pi = rvd("1.4M"); ri = rvd("1.3M"); ap = rvd("1.2M"); ar = rvd("1.1M")
  def num(x):
    try: return float(x)
    except: return None
  m["rvd_index"] = [[p["ym"], num(p["All Classes"]), num(r.get("All Classes")), num(p["Class A"]), num(r.get("Class A")), num(p["Class B"]), num(r.get("Class B")), p.get("All Classes - Remarks", "")]
                    for p, r in zip(pi, ri)]
  m["rvd_nt_avg"] = [[p["ym"], num(p["Class A New Territories"]), num(r["Class A New Territories"]), num(p["Class B New Territories"]), num(r["Class B New Territories"])] for p, r in zip(ap, ar)]
  # 土地註冊處
  lr = []
  for part in ("agt-6", "agt"):
    t1 = jget(f"https://www.landreg.gov.hk/json/monthly_agt/{part}/t1.json") or []
    t2 = jget(f"https://www.landreg.gov.hk/json/monthly_agt/{part}/t2.json") or []
    v = {x["Date"]: x for x in t2}
    for x in t1:
      d = x["Date"][:7]
      lr.append([d, x["Number of ASP for Residential Building Units"], x["Number of ASP for All Building Units"],
                 v.get(x["Date"], {}).get("Consideration of ASP for Residential Building Units")])
  seen = {}
  for r in lr:
    seen[r[0]] = r
  m["landreg"] = [seen[k] for k in sorted(seen) if k >= "2021-01"]
  # HIBOR
  base = "https://api.hkma.gov.hk/public/market-data-and-statistics"
  d = jget(f"{base}/daily-monetary-statistics/daily-figures-interbank-liquidity?pagesize=120&sortby=end_of_date&sortorder=desc")
  if d:
    m["hibor_daily"] = [[r["end_of_date"], r.get("hibor_overnight"), r.get("hibor_fixing_1m")] for r in reversed(d["result"]["records"])]
  d = jget(f"{base}/monthly-statistical-bulletin/er-ir/hk-interbank-ir-endperiod?segment=hibor.fixing&pagesize=96&sortby=end_of_month&sortorder=desc")
  if d:
    m["hibor_monthly"] = [[r["end_of_month"], r.get("ir_1m"), r.get("ir_3m"), r.get("ir_12m")] for r in reversed(d["result"]["records"])]
  old = load_old("market.json") or {}
  for k, v in old.items():
    if not m.get(k) and v:
      print("  沿用舊資料:", k); m[k] = v
  save("market.json", m)


# ---------------- 美聯 ----------------
def midland_token():
  # 美聯偶然回傳唔完整頁面，重試幾次
  for i in range(4):
    h = curl("https://www.midland.com.hk/zh-hk/list/buy/%E6%B2%B3%E7%95%94%E8%8A%B1%E5%9C%92-E-E00422") or ""
    mm = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    if mm:
      try:
        return json.loads(mm.group(1))["runtimeConfig"]["BUILD_TOKEN"]
      except Exception:
        pass
    print(f"  美聯 token 讀取失敗，第 {i+1} 次，稍後重試")
    time.sleep(20 * (i + 1))
  raise RuntimeError("美聯 token 讀取失敗")


def midland(est, tok):
  H = {"Authorization": f"Bearer {tok}", "Origin": "https://www.midland.com.hk", "Referer": "https://www.midland.com.hk/"}
  out, rents = [], []
  for tx, bucket in (("S", out), ("R", rents)):
    page = 1
    while True:
      d = jget(f"https://data.midland.com.hk/search/v2/properties?est_ids={est['mid']}&tx_type={tx}&page={page}&limit=100&lang=zh-hk", headers=H)
      if not d or not d.get("result"):
        break
      bucket += d["result"]
      if len(bucket) >= d.get("count", 0) or page > 10:
        break
      page += 1
  L = []
  for r in out:
    L.append(dict(src="midland", ref=r.get("serial_no"), price=r.get("price"), area=r.get("net_area") or None,
                  psf=r.get("price_over_net_area") or None, rooms=r.get("bedroom"),
                  bldg=(r.get("building") or {}).get("name"), phase=(r.get("phase") or {}).get("name"), floor=(r.get("floor_level") or {}).get("name"),
                  facing=(r.get("orientation") or {}).get("name"), updated=(r.get("update_date") or "")[:10],
                  tags=[x["name"] for x in (r.get("misc") or {}).get("sell", [])][:4], url=r.get("url_desc"),
                  lease=bool(r.get("tenancy"))))
  # 首次刊登日期：列表 API 冇提供，要讀放盤頁（有快取，只會讀新盤）
  need = [x for x in L if x["ref"] and x["ref"] not in PUBCACHE and x.get("url")]
  def getpub(x):
    h = curl(x["url"], retries=2, timeout=30)
    mm = re.search(r'"serial_no":"%s".{0,4000}?"first_pub_date":"([^"]+)"' % x["ref"], h, re.S) or re.search(r'"first_pub_date":"([^"]+)"', h)
    return x["ref"], (mm.group(1) if mm else None)
  with ThreadPoolExecutor(8) as ex:
    for ref, d in ex.map(getpub, need):
      if d: PUBCACHE[ref] = d
  for x in L:
    x["pub"] = PUBCACHE.get(x["ref"])
  R = [dict(rent=r.get("rent"), area=r.get("net_area")) for r in rents if r.get("rent")]
  # 屋苑資料
  name = up.quote(est["name"])
  h = curl(f"https://www.midland.com.hk/zh-hk/list/buy/{name}-E-{est['mid']}")
  meta = {}
  mm = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
  if mm:
    g = json.loads(mm.group(1))["props"]["pageProps"].get("geoData") or {}
    meta = {k: g.get(k) for k in ("avg_net_ft_price", "min_net_ft_price", "max_net_ft_price", "no_of_blocks", "total_flats", "no_of_storeys", "address", "op_date", "developer", "facilities", "merits", "management_co", "latitude", "longitude", "sell_count", "rent_count")}
    meta["school_net"] = (g.get("school_net") or [{}])[0].get("name") if isinstance(g.get("school_net"), list) else g.get("school_net")
    meta["mtr"] = g.get("mtr")
    meta["amenities"] = g.get("amenities")
    tx = (g.get("geo_transaction") or {})
    meta["recent_sold"] = [dict(price=x.get("price"), area=x.get("net_area"), rooms=x.get("bedroom"), bldg=x.get("building_name"), floor=x.get("floor"), gain=x.get("gain"), held=x.get("holding_period")) for x in tx.get("secondhand_sell", [])]
    meta["recent_rent"] = [dict(rent=x.get("price"), area=x.get("net_area"), rooms=x.get("bedroom"), bldg=x.get("building_name")) for x in tx.get("secondhand_rent", [])]
    meta["market_stat"] = g.get("market_stat")
    meta["market_stat_by_room"] = g.get("market_stat_by_room")
  return L, R, meta, len(out)


# ---------------- 中原 ----------------
def centanet(est):
  if not est.get("cen"):
    return [], [], 0
  out = []; off = 0; total = 0
  while True:
    d = jget("https://hk.centanet.com/findproperty/api/Post/Search", headers={"Platform": "Web", "Lang": "tc"},
             data={"postType": "Sale", "offset": off, "size": 100, "bigestAndEstate": [est["cen"]]})
    if not d or "data" not in d:
      raise RuntimeError(f"中原放盤讀取失敗（offset {off}）")  # 唔好當成冇盤
    total = d.get("count", 0)
    out += d.get("data", [])
    off += 100
    if off >= total or off > 600:
      break
  rents = []
  d = jget("https://hk.centanet.com/findproperty/api/Post/Search", headers={"Platform": "Web", "Lang": "tc"},
           data={"postType": "Rent", "offset": 0, "size": 100, "bigestAndEstate": [est["cen"]]})
  if d:
    rents = [dict(rent=(x.get("priceInfo") or {}).get("rent"), area=(x.get("areaInfo") or {}).get("nSize")) for x in d.get("data", []) if (x.get("priceInfo") or {}).get("rent")]
  L = []
  for x in out:
    dt_ = (x.get("displayText") or {}).get("addr", {})
    L.append(dict(src="centanet", ref=x.get("refNo"), price=(x.get("priceInfo") or {}).get("price"),
                  area=(x.get("areaInfo") or {}).get("nSize") or None, psf=(x.get("unitPriceInfo") or {}).get("nUnitPrice") or None,
                  rooms=x.get("bedroomCount"), bldg=((x.get("estateName")+" ") if x.get("bigEstateName") else "")+(x.get("buildingName") or ""), floor=x.get("yAxis"), facing=x.get("direction"),
                  updated=(x.get("updateDate") or "")[:10], tags=[v.get("name") for k, v in (x.get("displayLabel") or {}).items() if isinstance(v, dict) and v.get("show") and v.get("name")][:4],
                  url=x.get("detailUrl"), lease=bool(x.get("withLease")), pub=(x.get("publishDate") or None) and x["publishDate"] + "+08:00"))
  return L, rents, total


def centanet_tx(est):
  """中原成交紀錄（近 90 日，包括土地註冊處及中原自己成交）"""
  if not est.get("cen"):
    return []
  out = []; off = 0
  while True:
    d = jget("https://hk.centanet.com/findproperty/api/Transaction/Search", headers={"Platform": "Web", "Lang": "tc"},
             data={"offset": off, "size": 100, "bigestAndEstate": [est["cen"]], "day": "Day90"})
    if not d or "data" not in d:
      raise RuntimeError("中原成交讀取失敗")
    out += d["data"]; off += 100
    if off >= d.get("count", 0) or off >= 600:
      break
  T = []
  for x in out:
    if x.get("firstOrSecondHand") not in (None, "SecondHand") or not x.get("transactionPrice"):
      continue
    T.append(dict(id=x.get("id"), price=x["transactionPrice"], area=x.get("nArea") or None, rooms=x.get("bedroomCount"),
                  est=x.get("estateName"), bldg=x.get("buildingName") or "", floor=x.get("yAxis") or "", flat=x.get("xAxis") or "",
                  date=(x.get("insDate") or "")[:10], reg=(x.get("regDate") or "")[:10] or None, src=x.get("dataSource"),
                  url=x.get("detailUrl")))
  return T


# ---------------- 利嘉閣 ----------------
def ric_state(alias, tx="buy"):
  h = curl(f"https://www.ricacorp.com/zh-hk/property/list/{tx}/{up.quote(alias)}")
  mm = re.search(r'<script id="serverApp-state" type="application/json">(.*?)</script>', h, re.S)
  if not mm:
    return None
  s = mm.group(1).replace("&q;", '"').replace("&a;", "&").replace("&s;", "'").replace("&l;", "<").replace("&g;", ">")
  return json.loads(s)


def ricacorp(est):
  st = None
  for i in range(4):
    st = ric_state(est["ric"])
    if st and st.get("SEARCHFILTER"):
      break
    time.sleep(4)
  if not st or not st.get("SEARCHFILTER"):
    print("  ricacorp: no state", est["name"])
    return [], 0
  loc = st["SEARCHFILTER"].get("locationId")
  posts = list(st.get("POSTS") or [])
  total = st.get("POSTSTOTAL") or len(posts)
  pages = st.get("POSTSNUMPAGES") or 1
  for p in range(2, min(pages, 20) + 1):
    for k in range(4):  # 個別版面間中讀唔到，重試幾次
      d = jget(f"https://www.ricacorp.com/zh-hk/property/api/post?locationId={loc}&offset={(p-1)*10}&page={p}&txType=1",
               headers={"x-custom-header": "www.ricacorp.com/zh-hk/property"})
      if d and d.get("results"):
        posts += d["results"]; break
      time.sleep(2 + 3 * k)
    time.sleep(0.6)
  L = []
  seen = set()
  for x in posts:
    if x.get("postNo") in seen:
      continue
    seen.add(x.get("postNo"))
    L.append(dict(src="ricacorp", ref=x.get("postNo"), price=x.get("marketPrice"), area=x.get("saleableArea") or None,
                  psf=round(x["unitPrice"]) if x.get("unitPrice") else None, rooms=x.get("room"),
                  bldg=(x.get("displayText") or "").replace(est["name"], "").strip(), floor=x.get("floorZoneText"), facing=x.get("directionText"),
                  updated=dt.datetime.fromtimestamp(x["overallDateModified"] / 1000).strftime("%Y-%m-%d") if x.get("overallDateModified") else "",
                  tags=(x.get("policyTags") or [])[:4], url="https://www.ricacorp.com/zh-hk/property/detail/" + (x.get("aliasV4") or x.get("alias") or ""), lease=False))
  return L, total


# ---------------- 世紀21奇豐 ----------------
C21 = "https://www.century21-goodwin.com"
C21F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "c21_detail.json")
C21D = json.load(open(C21F, encoding="utf-8")) if os.path.exists(C21F) else {}
_txt = lambda h: html.unescape(re.sub(r"<[^>]+>", "", re.sub(r'<span class="material-icons">.*?</span>', "", h or ""))).strip()


def c21_detail(pid):
  """詳情頁：樓層、間隔、座向、更新日期（每個盤只讀一次，之後用快取）"""
  h = curl(f"{C21}/zh-hk/property/{pid}", retries=2)
  if not h:
    return None
  t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
  t = "|".join(x.strip() for x in re.sub(r"<[^>]+>", "|", t).split("|") if x.strip())
  g = lambda k: (re.search(r"\|" + k + r"\|([^|]+)\|", t) or [None, None])[1]
  upd = re.search(r"\|更新\|:\s*\|(\d{4}-\d\d-\d\d)", t)
  rooms = g("間隔"); rn = re.match(r"(\d+)房", rooms or "")
  return dict(floor=g("層數"), facing=g("座向"), rooms=int(rn.group(1)) if rn else (0 if rooms and "開放" in rooms else None),
              updated=upd.group(1) if upd else "")


def c21_paths(est):
  """世紀21 屋苑列表路徑：c21 可以係數字、路徑或清單；冇就由 c21_seed 放盤詳情頁搵 listUrl（結果快取）"""
  v = est.get("c21")
  vs = v if isinstance(v, list) else ([v] if v else [])
  out = [x if isinstance(x, str) else f"{est['name']}-e-{x}" for x in vs]
  cache = C21D.setdefault("_eid", {})
  if est.get("c21_seed"):
    found = cache.get(est["id"]) or []
    if not found:
      for pid in est["c21_seed"]:
        h = curl(f"{C21}/zh-hk/property/{pid}", retries=2) or ""
        for m in re.findall(r'/zh-hk/property-list/sale/([^"?\\/]+?-e-\d+)', h):
          m = up.unquote(m)
          if est["name"] in m and m not in found:
            found.append(m)
      if found:
        cache[est["id"]] = found
    out += [x for x in found if x not in out]
  return out


def c21_link(est):
  """網頁連結：只用已知／已快取嘅路徑（唔會喺 GitHub 伺服器連世紀21）"""
  v = est.get("c21"); vs = v if isinstance(v, list) else ([v] if v else [])
  ps = [x if isinstance(x, str) else f"{est['name']}-e-{x}" for x in vs] + (C21D.get("_eid", {}).get(est["id"]) or [])
  return f"{C21}/zh-hk/property-list/sale/{up.quote(ps[0])}" if ps else f"{C21}/zh-hk/property-list/sale/{up.quote(est['name'])}"


def century21(est):
  paths = c21_paths(est)
  if not paths:
    return [], 0
  L, N, seen = [], 0, set()
  for path in paths:
    try:
      l, n = century21_one(est, path)
    except Exception as ex:
      print(f"  世紀21 {path} 失敗：{ex}", flush=True)
      if len(paths) == 1 and not est.get("c21_seed"):
        raise
      continue
    N += n
    for x in l:
      if x["ref"] not in seen:
        seen.add(x["ref"]); L.append(x)
  return L, N


def century21_one(est, path):
  base = f"{C21}/zh-hk/property-list/sale/{up.quote(path)}?sort=updated&order=desc"
  items, total, p = [], None, 1
  while p <= 20:
    h = ""
    for k in range(3):
      h = curl(base + (f"&page={p}" if p > 1 else ""))
      if 'class="total"' in h or "property-list-item" in h:
        break
      time.sleep(3 + 3 * k)
    if not h:
      raise RuntimeError("世紀21讀取失敗")
    if total is None:
      m = re.search(r'class="total">(\d+)<', h)
      if not m:
        raise RuntimeError("世紀21版面異常")
      total = int(m.group(1))
    blocks = re.split(r'<div class="property-list-item property-list-item-sale', h)[1:]
    for b in blocks:
      m = re.search(r'href="/zh-hk/property/([A-Z]+\d+)/([^"]*)"', b)
      if not m:
        continue
      title = _txt((re.search(r"<h3>(.*?)</h3>", b, re.S) or [None, ""])[1])
      area = re.search(r"<label>實</label><div class=\"value\">([\d,]+)", b)
      psf = re.search(r"<label>實</label>.*?class=\"ft_price\">@([\d,]+)", b, re.S)
      price = re.search(r"<label>售</label><span><span class=\"sign\">\$</span>([\d.,]+)(?:<!-- -->)?\s*<span class=\"suffix\">(萬|億)", b)
      tags = [_txt(x) for x in re.findall(r'class="tag hit_tags[^"]*">(.*?)</a>', b.split('class="section_mobile"')[0], re.S)]
      sp = _txt((re.search(r'class="selling_point_layout">.*?<div class="text">(.*?)</div>', b, re.S) or [None, ""])[1])
      items.append(dict(id=m.group(1), path=m.group(2), title=title, sp=sp,
                        area=int(area.group(1).replace(",", "")) if area else None,
                        psf=int(psf.group(1).replace(",", "")) if psf else None,
                        price=(float(price.group(1).replace(",", "")) * (1e8 if price.group(2) == "億" else 1e4)) if price else None,
                        tags=[x for x in tags if x][:4]))
    if not blocks or len({x["id"] for x in items}) >= total:
      break
    p += 1; time.sleep(0.8)
  # 詳情頁每次都重新讀（更新日期會變），讀唔到就用上次快取
  ids = list(dict.fromkeys(x["id"] for x in items if x["price"]))
  with ThreadPoolExecutor(4) as ex:
    for pid, d in zip(ids, ex.map(c21_detail, ids)):
      if d: C21D[pid] = d
  L, seen = [], set()
  for x in items:
    if x["id"] in seen or not x["price"]:
      continue
    seen.add(x["id"])
    d = C21D.get(x["id"]) or {}
    bl = re.sub(r"^沙田\s*|^馬鞍山\s*|^大圍\s*", "", x["title"]).replace(est["name"], "").strip()
    bl = re.sub(r"第0*(\d+)期", r"\1期", bl); bl = re.sub(r"第0*(\d+)座", r"\1座", bl); bl = re.sub(r"\s*第$", "", bl).strip()
    L.append(dict(src="c21", ref=x["id"], price=x["price"], area=x["area"], psf=x["psf"], rooms=d.get("rooms"),
                  bldg=bl, floor=d.get("floor"), facing=d.get("facing"), updated=d.get("updated") or "",
                  tags=(x["tags"] + ([x["sp"]] if x["sp"] else []))[:4], url=f"{C21}/zh-hk/property/{x['id']}", lease=False))
  return L, total


def c21_all():
  """只讀世紀21（GitHub 伺服器被擋，喺香港電腦執行），結果存入 site/data/c21.json"""
  now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M")
  out = {"generated": now, "estates": {}}
  # 先試一次：連唔到世紀21就即刻停（保留上次資料），唔好逐個屋苑重試拖幾十分鐘
  probe = curl(f"{C21}/zh-hk/property-list/sale/{up.quote('沙田第一城')}-e-1", timeout=30, retries=2)
  if 'class="total"' not in probe and "property-list-item" not in probe:
    raise SystemExit(f"連唔到世紀21（回應 {len(probe)} 字元），保留上次資料")
  for e in ESTATES:
    if e.get("parent"):
      continue
    try:
      L, N = century21(e)
    except Exception as ex:
      print(e["name"], "失敗", ex, flush=True); L, N = [], 0
    print("  路徑:", c21_paths(e) if e.get("c21_seed") else e.get("c21"), flush=True)
    for x in L:
      x["estate"] = e["id"]
    print(e["name"], len(L), N, flush=True)
    out["estates"][e["id"]] = dict(L=L, N=N)
  if sum(len(v["L"]) for v in out["estates"].values()) < 100:
    raise SystemExit("世紀21放盤太少，唔覆蓋舊資料")
  json.dump(C21D, open(C21F, "w", encoding="utf-8"), ensure_ascii=False)
  save("c21.json", out)


def midland_all():
  """只讀美聯（喺香港電腦嘅 self-hosted runner 執行），結果存入 site/data/midland.json"""
  tok = midland_token()
  now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M")
  out = {"generated": now, "estates": {}}
  # 先試一次：連唔到世紀21就即刻停（保留上次資料），唔好逐個屋苑重試拖幾十分鐘
  probe = curl(f"{C21}/zh-hk/property-list/sale/{up.quote('沙田第一城')}-e-1", timeout=30, retries=2)
  if 'class="total"' not in probe and "property-list-item" not in probe:
    raise SystemExit(f"連唔到世紀21（回應 {len(probe)} 字元），保留上次資料")
  for e in ESTATES:
    if e.get("parent"):
      continue
    L, R, meta, N = midland(e, tok)
    for x in L:
      x["estate"] = e["id"]
    print(e["name"], len(L))
    out["estates"][e["id"]] = dict(L=L, R=R, meta=meta, N=N)
  if sum(len(v["L"]) for v in out["estates"].values()) < 100:
    raise SystemExit("美聯放盤太少，唔覆蓋舊資料")
  json.dump(PUBCACHE, open(PUBF, "w"))
  save("midland.json", out)


def listings():
  """每個來源獨立處理：讀唔到（例如美聯擋海外 IP）就沿用上次資料，並記錄喺 status.json"""
  oldL = load_old("listings_agency.json") or []
  oldE = {e["id"]: e for e in (load_old("estates.json") or [])}
  status = load_old("status.json") or {}
  now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M")
  ok = {"midland": True, "centanet": True, "ricacorp": True, "c21": True}
  MF = load_old("midland.json") if os.environ.get("MIDLAND_FROM_FILE") else None
  GF = load_old("c21.json") if os.environ.get("MIDLAND_FROM_FILE") else None
  if os.environ.get("MIDLAND_FROM_FILE"):
    gen = (GF or {}).get("generated")
    ok["c21"] = bool(gen) and (dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None) - dt.datetime.fromisoformat(gen)).total_seconds() < 5 * 3600
    if gen:
      status.setdefault("c21", {})["last_ok"] = gen
  if os.environ.get("MIDLAND_FROM_FILE"):
    tok = None  # GitHub 伺服器被美聯擋，改用 self-hosted runner 存低嘅 midland.json
    gen = (MF or {}).get("generated")
    fresh = bool(gen) and (dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None) - dt.datetime.fromisoformat(gen)).total_seconds() < 5 * 3600
    ok["midland"] = fresh
    if gen:
      status.setdefault("midland", {})["last_ok"] = gen
  else:
    try:
      tok = midland_token()
    except Exception as ex:
      print("  美聯 token 失敗:", str(ex)[:80]); tok = None; ok["midland"] = False
  estates_out = []
  allL = []
  for e in ESTATES:
    if e.get("parent"):
      continue  # 分拆屋苑（海濤居）喺母屋苑處理
    print("==", e["name"])
    prev = oldE.get(e["id"], {})
    ch = CHILD.get(e["id"])
    ids = {e["id"]} | ({ch["id"]} if ch else set())
    keep = lambda src: [x for x in oldL if x["src"] == src and x.get("estate") in ids]
    pc = prev.get("counts", {})
    mL = mR = None; meta = prev.get("meta", {}); mN = pc.get("midland")
    if MF and e["id"] in MF.get("estates", {}):
      d_ = MF["estates"][e["id"]]
      mL, mR, meta, mN = d_["L"], d_["R"], d_["meta"], d_["N"]
    elif tok:
      try:
        mL, mR, meta, mN = midland(e, tok)
      except Exception as ex:
        print("  美聯失敗:", str(ex)[:80]); ok["midland"] = False
    try:
      cL, cR, cN = centanet(e)
    except Exception as ex:
      print("  中原失敗:", str(ex)[:80]); ok["centanet"] = False; cL, cR, cN = None, None, pc.get("centanet")
    try:
      rL, rN = ricacorp(e)
    except Exception as ex:
      print("  利嘉閣失敗:", str(ex)[:80]); ok["ricacorp"] = False; rL, rN = None, pc.get("ricacorp")
    if os.environ.get("MIDLAND_FROM_FILE"):
      d_ = (GF or {}).get("estates", {}).get(e["id"])
      gL, gN = (d_["L"], d_["N"]) if d_ else (None, pc.get("c21"))
    else:
      try:
        gL, gN = century21(e)
      except Exception as ex:
        print("  世紀21失敗:", str(ex)[:80]); ok["c21"] = False; gL, gN = None, pc.get("c21")
    # 某屋苑盤數比上次少一半以上（例如回傳 0 個），多數係讀取出錯：沿用上次資料
    def sane(name, new, src):
      old = keep(src)
      if new is not None and len(old) >= 4 and len(new) < 0.5 * len(old):
        print(f"  {name}異常：{len(new)} < 上次 {len(old)}，沿用上次"); ok[src] = False
        return None
      return new
    cL = sane("中原", cL, "centanet"); rL = sane("利嘉閣", rL, "ricacorp"); gL = sane("世紀21", gL, "c21")
    if cL is None: cN = pc.get("centanet", cN)
    if rL is None: rN = pc.get("ricacorp", rN)
    if gL is None: gN = pc.get("c21", gN)
    for x in (mL or []) + (cL or []) + (rL or []) + (gL or []):
      x["estate"] = e["id"]
    mL = keep("midland") if mL is None else mL
    cL = keep("centanet") if cL is None else cL
    rL = keep("ricacorp") if rL is None else rL
    gL = keep("c21") if gL is None else gL
    print(f"  midland {len(mL)}  centanet {len(cL)}/{cN}  ricacorp {len(rL)}/{rN}  c21 {len(gL)}/{gN}")
    if mR is None or cR is None:
      rents = prev.get("rents", [])
    else:
      rents = [r for r in mR + cR if r.get("rent") and r.get("area")]
    counts = dict(midland=mN, centanet=cN, ricacorp=rN, c21=gN)
    if ch:  # 新港城放盤分拆出海濤居
      sub = {}
      for k, Ls in (("midland", mL), ("centanet", cL), ("ricacorp", rL), ("c21", gL)):
        for x in Ls:
          x["estate"] = ch["id"] if is_child(x) else e["id"]
        sub[k] = sum(1 for x in Ls if x["estate"] == ch["id"])
      chc = {k: sub[k] for k in counts}
      counts = {k: (v - sub[k] if v is not None else None) for k, v in counts.items()}
      cm = dict(meta or {}); cm.update(ch.get("meta") or {})
      for k in ("recent_sold", "recent_rent", "market_stat", "market_stat_by_room", "sell_count", "rent_count", "avg_net_ft_price", "min_net_ft_price", "max_net_ft_price", "developer"):
        cm.pop(k, None)
      print(f"  分拆 {ch['name']}：{chc}")
      estates_out.append(dict(id=ch["id"], name=ch["name"], area=ch["area"], meta=cm, rents=rents, counts=chc, parent=e["id"],
                              links=dict(midland="https://www.midland.com.hk/zh-hk/list/buy/%E6%B5%B7%E6%BF%A4%E5%B1%85-P-P000000133",
                                         centanet=f"https://hk.centanet.com/findproperty/list/buy/{up.quote(e['name'])}_{e['cen']}",
                                         ricacorp="https://www.ricacorp.com/zh-hk/property/list/buy/" + up.quote("5期-海濤居-phase-新港城-bigest-hk"),
                                         c21=c21_link(e))))
    allL += mL + cL + rL + gL
    estates_out.append(dict(id=e["id"], name=e["name"], area=e["area"], meta=meta, rents=rents,
                            counts=counts,
                            links=dict(
                              midland=f"https://www.midland.com.hk/zh-hk/list/buy/{up.quote(e['name'])}-E-{e['mid']}",
                              centanet=(f"https://hk.centanet.com/findproperty/list/buy/{up.quote(e['name'])}_{e['cen']}" if e.get("cen") else f"https://hk.centanet.com/findproperty/list/buy?q={up.quote(e['name'])}"),
                              ricacorp=f"https://www.ricacorp.com/zh-hk/property/list/buy/{up.quote(e['ric'])}",
                              c21=c21_link(e))))
  order = [e["id"] for e in ESTATES]
  estates_out.sort(key=lambda x: order.index(x["id"]))
  # 中原成交紀錄：用嚟判斷已下架放盤係咪已售出
  oldT = load_old("transactions.json") or {}
  T = {}
  for e in ESTATES:
    if e.get("parent"):
      continue
    try:
      T[e["id"]] = centanet_tx(e)
    except Exception as ex:
      print("  成交失敗:", e["name"], str(ex)[:80]); T[e["id"]] = oldT.get(e["id"], []) + oldT.get(CHILD.get(e["id"], {}).get("id"), [])
    ch = CHILD.get(e["id"])
    if ch:
      T[ch["id"]] = [t for t in T[e["id"]] if is_child(t)]
      T[e["id"]] = [t for t in T[e["id"]] if not is_child(t)]
  save("transactions.json", T)
  print("成交紀錄", sum(len(v) for v in T.values()))
  for k, v in ok.items():
    st_ = status.setdefault(k, {})
    st_["ok"] = v; st_["checked"] = now
    if v and not (k in ("midland", "c21") and os.environ.get("MIDLAND_FROM_FILE")): st_["last_ok"] = now
  json.dump(PUBCACHE, open(PUBF, "w"))
  if not os.environ.get("MIDLAND_FROM_FILE"):
    json.dump(C21D, open(C21F, "w", encoding="utf-8"), ensure_ascii=False)
  save("status.json", status)
  save("estates.json", estates_out)
  save("listings_agency.json", allL)


if __name__ == "__main__":
  what = sys.argv[1:] or ["market", "listings"]
  if "market" in what:
    market()
  if "midland" in what:
    midland_all()
  if "c21" in what:
    c21_all()
  if "listings" in what:
    listings()
