import json
import math
import os
import re
from collections import Counter
from glob import glob

from core.db import get_conn, REPO_DIR, STYLE_DNA_PATH
from core.quality_rules import apply_typo_fixes, detect_typos, load_quality_rules

STOPWORDS = {
    "있는", "하는", "되는", "없는", "같은", "통해", "위한", "대한", "그리고", "또한", "하지만",
    "그래서", "정말", "너무", "많이", "모두", "함께", "이번", "오늘", "바로", "더욱", "매우",
    "있어요", "합니다", "입니다", "했습니다", "되었어요", "드렸어요", "소개", "안녕하세요",
    "경우", "정도", "부분", "전체", "진행", "완료", "마감", "사용", "가능", "시공", "공간"
}

REGION_TAG_CANDIDATES = [
    ("명지", ["명지인테리어", "명지국제신도시인테리어", "강서구인테리어"]),
    ("사하", ["사하구인테리어", "하단인테리어", "장림인테리어"]),
    ("장림", ["장림인테리어", "사하구아파트리모델링", "부산구축리모델링"]),
    ("하단", ["하단인테리어", "사하구리모델링", "부산아파트리모델링"]),
    ("다대", ["다대포인테리어", "사하구아파트인테리어", "다대롯데캐슬인테리어"]),
    ("사상", ["사상구인테리어", "엄궁인테리어", "부산건자재쇼룸"]),
    ("엄궁", ["엄궁인테리어", "사상구리모델링", "엄궁아파트인테리어"]),
    ("해운대", ["해운대인테리어", "해운대아파트리모델링", "좌동인테리어"]),
    ("센텀", ["센텀인테리어", "해운대욕실리모델링", "해운대아파트인테리어"]),
    ("수영", ["수영구인테리어", "광안리인테리어", "부산아파트리모델링"]),
    ("동래", ["동래구인테리어", "명륜동인테리어", "안락동인테리어"]),
    ("명륜", ["명륜동인테리어", "동래구아파트인테리어", "부산신혼집인테리어"]),
    ("기장", ["기장인테리어", "정관인테리어", "일광인테리어"]),
    ("정관", ["정관인테리어", "정관타운하우스인테리어", "기장리모델링"]),
    ("일광", ["일광인테리어", "기장아파트인테리어", "일광비스타동원"]),
    ("부산진", ["부산진구인테리어", "서면인테리어", "전포동인테리어"]),
    ("서면", ["서면인테리어", "부산진구아파트리모델링", "전포동인테리어"]),
    ("전포", ["전포동인테리어", "부산진구리모델링", "부산구축아파트인테리어"]),
    ("울산", ["울산인테리어", "울산입주인테리어", "울산다운2지구인테리어"]),
    ("우미린", ["울산우미린인테리어", "울산신축입주인테리어", "울산맞춤가구"]),
    ("창원", ["창원인테리어", "경남인테리어", "창원맞춤가구"]),
    ("김해", ["김해인테리어", "김해맞춤가구", "경남아파트인테리어"]),
    ("양산", ["양산인테리어", "양산아파트리모델링", "경남구축올수리"]),
    ("거제", ["거제인테리어", "경남주택리모델링", "거제리모델링"]),
]

WORK_TAG_CANDIDATES = [
    (["욕실", "화장실", "조적", "포세린", "UBR"], ["부산욕실리모델링", "600각포세린욕실", "화장실방수시공"]),
    (["주방", "싱크대", "냉장고장", "팬트리", "펜트리", "대면형"], ["부산주방인테리어", "현대리바트주방", "주방리모델링"]),
    (["필름", "보닥필름", "보닥월", "방염"], ["현대보닥필름", "인테리어필름리폼", "보닥월시공"]),
    (["맞춤가구", "붙박이장", "더룸", "아이방", "학생방", "드레스룸", "책장"], ["부산맞춤가구", "리바트더룸솔루션", "좁은방맞춤가구"]),
    (["샤시", "샷시", "창호", "단열", "결로", "터닝도어"], ["부산창호교체", "구축아파트단열", "1등급샤시시공"]),
    (["도배", "디아망", "무몰딩", "히든도어", "마루", "아르톤", "에디톤", "장판"], ["디아망도배", "무몰딩인테리어", "강마루돌마루시공"]),
    (["관공서", "공공기관", "상가", "사무실", "카페트", "미술관", "아트센터"], ["부산관공서인테리어", "방염필름시공", "공공기관수의계약"]),
]


def _clean_text(s):
    s = re.sub(r"https?://\S+", " ", s or "")
    s = re.sub(r"#\S+", " ", s)
    s = re.sub(r"[^0-9A-Za-z가-힣\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _word_tokens(s):
    return [t for t in _clean_text(s).split() if len(t) >= 2]


def _char_ngrams(s, n=4):
    c = re.sub(r"\s+", "", _clean_text(s))
    if len(c) < n:
        return {c} if c else set()
    return {c[i : i + n] for i in range(len(c) - n + 1)}


def _word_shingles(s, n=3):
    toks = _word_tokens(s)
    if len(toks) < n:
        return {" ".join(toks)} if toks else set()
    return {" ".join(toks[i : i + n]) for i in range(len(toks) - n + 1)}


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / len(a | b) if inter else 0.0


def _containment(small, big):
    if not small or not big:
        return 0.0
    return len(small & big) / len(small)


def _classify_ending(sent):
    s = re.sub(r"[.!?\s~♡♥✨⭐😊👍👇▶◀•·\"')\]>]+$", "", sent.strip())
    if not s:
        return "other"
    if re.search(r"(습니다|합니다|됩니다|입니다|드립니다|보겠습니다|였습니다|겠습니다|집니다|납니다)$", s):
        return "formal_sumnida"
    if re.search(r"(해요|했어요|이에요|예요|거예요|에요|아요|어요|워요|돼요|줘요|가요|와요|나요|려요|게요|볼게요|드릴게요|있어요|없어요|같아요|좋아요|완성했어요|시공했어요|진행했어요|마감했어요|교체했어요|선택했어요)$", s):
        return "polite_haeyo"
    if re.search(r"(죠|네요|군요|지요|거든요|잖아요|래요|대요|던데요|는데요|랍니다|인가요|할까요|일까요)$", s):
        return "conversational_jyo_neyo"
    if not re.search(r"(요|다|까)$", s):
        return "noun_or_fragment"
    return "other"


WOOJIN_USER_DICT_WORDS = [
    "보닥필름",
    "보닥월",
    "현대보닥월",
    "디아망",
    "에디톤",
    "졸리컷",
    "휴젠뜨",
    "융스위치",
    "더룸솔루션",
    "깜포르테",
    "무몰딩",
    "9mm문선",
    "히든도어",
    "조적욕조",
    "매립수전",
    "포세린",
]

_KIWI_SINGLETON = None
_KIWI_ENGINE = "regex_fallback"


def init_kiwi_singleton():
    """Initialize Kiwi(num_workers=4) singleton once and register Woojin domain terms."""
    global _KIWI_SINGLETON, _KIWI_ENGINE
    if _KIWI_SINGLETON is not None:
        return _KIWI_SINGLETON, _KIWI_ENGINE
    try:
        from kiwipiepy import Kiwi

        kiwi = Kiwi(num_workers=4)
        for word in WOOJIN_USER_DICT_WORDS:
            try:
                kiwi.add_user_word(word, "NNP", 10.0)
            except Exception:
                pass
        _KIWI_SINGLETON = kiwi
        _KIWI_ENGINE = "kiwipiepy"
    except Exception:
        _KIWI_SINGLETON = None
        _KIWI_ENGINE = "regex_fallback"
    return _KIWI_SINGLETON, _KIWI_ENGINE


class BlogStudioAnalyzer:
    def __init__(self, kiwi_instance=None, load_on_init: bool = True):
        if kiwi_instance is not None:
            self.kiwi = kiwi_instance
            self.morph_engine = "kiwipiepy"
        else:
            self.kiwi, self.morph_engine = init_kiwi_singleton()

        self.style_dna = {}
        self.blog_docs = []
        self.df = Counter()
        self.hp_docs = []
        if load_on_init:
            self.reload_index()

    def reload_index(self):
        if os.path.exists(STYLE_DNA_PATH):
            with open(STYLE_DNA_PATH, "r", encoding="utf-8") as f:
                self.style_dna = json.load(f)

        # Build in-memory index of 287 blog posts for <1s similarity lookup
        conn = get_conn()
        rows = conn.execute("SELECT log_no, title, add_date, body_text FROM posts").fetchall()
        conn.close()

        self.df = Counter()
        raw_docs = []
        for r in rows:
            txt = f"{r['title']}\n{r['body_text'] or ''}"
            toks = Counter(_word_tokens(txt))
            for t in toks:
                self.df[t] += 1
            raw_docs.append({
                "logNo": r["log_no"],
                "title": r["title"],
                "addDate": r["add_date"],
                "toks": toks,
                "cg4": _char_ngrams(r["body_text"] or "", 4),
                "sh3": _word_shingles(r["body_text"] or "", 3),
            })

        N = max(len(raw_docs), 1)
        self.blog_docs = []
        for d in raw_docs:
            vec = {}
            norm_sq = 0.0
            for t, tf in d["toks"].items():
                idf = math.log((N + 1) / (self.df[t] + 1)) + 1.0
                w = (1.0 + math.log(tf)) * idf
                vec[t] = w
                norm_sq += w * w
            d["vec"] = vec
            d["norm"] = math.sqrt(norm_sq) if norm_sq > 0 else 1.0
            self.blog_docs.append(d)

        # Load homepage project docs + llms-full.txt / llms.txt
        self.hp_docs = []
        for path in sorted(glob(os.path.join(REPO_DIR, "src", "content", "projects", "*.md"))):
            slug = os.path.splitext(os.path.basename(path))[0]
            with open(path, "r", encoding="utf-8") as f:
                raw = f.read()
            parts = raw.split("---", 2)
            body = parts[2] if len(parts) >= 3 else raw
            body = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", body)
            body = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", body)
            body = re.sub(r"[#*`>|_]", " ", body)
            self.hp_docs.append({
                "source": f"project:{slug}",
                "cg6": _char_ngrams(body, 6),
                "sh3": _word_shingles(body, 3),
                "cg4": _char_ngrams(body, 4),
            })
        for llms_name in ("llms-full.txt", "llms.txt"):
            llms_path = os.path.join(REPO_DIR, "dist", llms_name)
            if os.path.exists(llms_path):
                with open(llms_path, "r", encoding="utf-8") as f:
                    raw = f.read()
                self.hp_docs.append({
                    "source": llms_name,
                    "cg6": _char_ngrams(raw, 6),
                    "sh3": _word_shingles(raw, 3),
                    "cg4": _char_ngrams(raw, 4),
                })
                break

    def extract_nouns(self, text):
        nouns = []
        total_content = 0
        if self.kiwi:
            for tok in self.kiwi.tokenize(text or ""):
                if tok.tag in ("NNG", "NNP", "VV", "VA"):
                    total_content += 1
                if tok.tag in ("NNG", "NNP") and len(tok.form) >= 2 and tok.form not in STOPWORDS:
                    nouns.append(tok.form)
        else:
            words = re.findall(r"[가-힣]{2,10}", text or "")
            total_content = len(words)
            for w in words:
                w2 = re.sub(r"(은|는|이|가|을|를|의|에|로|으로|와|과|도|만|까지|에서|부터)$", "", w)
                if len(w2) >= 2 and w2 not in STOPWORDS:
                    nouns.append(w2)
        return nouns, max(total_content, 1)

    def _pick_deeplink(self, full_text):
        links = self.style_dna.get("homepageDeepLinks", [])
        best = None
        best_hits = 0
        for item in links:
            kws = item.get("keywords") or []
            hits = sum(1 for k in kws if k.lower() in full_text.lower())
            if hits > best_hits:
                best_hits = hits
                best = item
        if best:
            return best
        return links[-1] if links else {
            "topic": "공식 포트폴리오",
            "url": "https://woojin-total-housing.pages.dev/projects/",
            "label": "우진토탈하우징 공식 시공 사례",
        }

    def _generate_332_tags(self, title, body, target_kw):
        body_no_hash = re.sub(r"#\S+", " ", body or "")
        primary = f"{title} {target_kw}"
        full = f"{primary} {body_no_hash}"
        # 3 Region/Complex tags (prioritize title & target keyword before body)
        reg_tags = []
        for scope in (primary, full):
            for key, cands in REGION_TAG_CANDIDATES:
                if key in scope:
                    for c in cands:
                        if c not in reg_tags and len(reg_tags) < 3:
                            reg_tags.append(c)
            if len(reg_tags) >= 3:
                break
        for fallback in ["부산인테리어", "부산아파트리모델링", "부산사상구인테리어"]:
            if len(reg_tags) < 3 and fallback not in reg_tags:
                reg_tags.append(fallback)

        # 3 Work/Material tags
        work_tags = []
        for keys, cands in WORK_TAG_CANDIDATES:
            if any(k in full for k in keys):
                for c in cands:
                    if c not in work_tags and len(work_tags) < 3:
                        work_tags.append(c)
        for fallback in ["아파트부분리모델링", "부산건자재직영", "인테리어시공후기"]:
            if len(work_tags) < 3 and fallback not in work_tags:
                work_tags.append(fallback)

        # 2 Brand/Showroom tags (varied, zero typo)
        brand_tags = ["우진토탈하우징", "부산건축자재판매단지"]
        if "쇼룸" in full or "리바트" in full:
            brand_tags[1] = "엄궁동인테리어쇼룸"

        combined = []
        for t in reg_tags[:3] + work_tags[:3] + brand_tags[:2]:
            if t not in combined and t != "명지아파트인테리":
                combined.append(t)
        return {
            "regionTags": reg_tags[:3],
            "workTags": work_tags[:3],
            "brandTags": brand_tags[:2],
            "allTags": combined[:8],
            "hashtagLine": " ".join(f"#{t}" for t in combined[:8]),
        }

    def analyze_draft(self, title, body, image_count=25, target_keyword="", editing_log_no="", cta_rotation=None):
        title = (title or "").strip()
        body = (body or "").strip()
        target_keyword = (target_keyword or "").strip()
        full_text = f"{title}\n{body}"

        # 1. Basic specs & readability (exclude [사진 삽입 가이드: ...] and markdown images ![...](...) from body text metrics)
        photo_marker_matches = re.findall(r"\[사진\s*삽입\s*가이드[^\]]*\]", body)
        md_image_matches = re.findall(r"!\[[^\]]*\]\([^)\s]+\)", body)
        clean_body_for_spec = re.sub(r"!\[[^\]]*\]\([^)\s]+\)", "", body)
        clean_body_for_spec = re.sub(r"\[사진\s*삽입\s*가이드[^\]]*\]", "", clean_body_for_spec)
        clean_body_for_spec = re.sub(r"\n{3,}", "\n\n", clean_body_for_spec).strip()
        chars_with = len(clean_body_for_spec)
        chars_no = len(re.sub(r"\s+", "", clean_body_for_spec))
        words = clean_body_for_spec.split()
        paras = [p.strip() for p in clean_body_for_spec.splitlines() if p.strip()]
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", clean_body_for_spec) if len(re.sub(r"[^가-힣0-9A-Za-z]", "", s)) >= 4]
        detected_imgs = len(photo_marker_matches) + len(md_image_matches)
        img_cnt = max(int(image_count or 0), detected_imgs if not image_count else 0)
        cpi = round(chars_no / img_cnt, 1) if img_cnt > 0 else float(chars_no)
        avg_para_chars = round(chars_no / max(len(paras), 1), 1)

        char_status = "적정" if 2200 <= chars_no <= 3700 else ("부족" if chars_no < 2200 else "다소 김")
        img_status = "적정" if 20 <= img_cnt <= 40 else ("부족" if img_cnt < 20 else "과다")
        cpi_status = "적정" if 75 <= cpi <= 115 else ("텍스트 부족" if cpi < 75 else "텍스트 밀도 높음")

        spec_score = 100
        if chars_no < 1500:
            spec_score -= 30
        elif chars_no < 2200:
            spec_score -= 12
        elif chars_no > 4800:
            spec_score -= 10
        if img_cnt < 10 or img_cnt > 55:
            spec_score -= 15
        elif img_cnt < 20 or img_cnt > 40:
            spec_score -= 6
        if img_cnt > 0 and (cpi < 55 or cpi > 160):
            spec_score -= 12
        elif img_cnt > 0 and (cpi < 75 or cpi > 115):
            spec_score -= 5
        if avg_para_chars > 140:
            spec_score -= 10  # Wall of text hurts mobile readability
        spec_score = max(0, min(100, spec_score))

        # 2. Morpheme analysis (Kiwi) — strip photo placeholder markers like [사진 삽입 가이드: ...]
        morph_text = re.sub(r"\[사진\s*삽입\s*가이드[^\]]*\]", " ", full_text)
        morph_text = re.sub(r"\[사진[^\]]*\]", " ", morph_text)
        nouns, total_content = self.extract_nouns(morph_text)
        noun_counts = Counter(nouns)
        top20_nouns = [{"word": w, "count": c} for w, c in noun_counts.most_common(20)]
        unique_ratio = round(len(noun_counts) / max(len(nouns), 1) * 100, 1) if nouns else 0.0

        kw_count = 0
        kw_token_counts = {}
        if target_keyword:
            kw_count = full_text.lower().count(target_keyword.lower())
            for kt in [x for x in target_keyword.split() if len(x) >= 2]:
                kw_token_counts[kt] = full_text.lower().count(kt.lower())

        overstuffed = []
        for w, c in noun_counts.most_common(10):
            density = (c / max(len(nouns), 1)) * 100
            if c >= 18 or (len(nouns) >= 80 and density > 5.0):
                overstuffed.append({"word": w, "count": c, "densityPct": round(density, 1)})

        morph_score = 100
        if overstuffed:
            morph_score -= min(35, len(overstuffed) * 15)
        if unique_ratio < 32 and len(nouns) > 50:
            morph_score -= 15
        if target_keyword and kw_count == 0 and all(v == 0 for v in kw_token_counts.values()):
            morph_score -= 20
        elif target_keyword and kw_count > 12:
            morph_score -= 15
        morph_score = max(0, min(100, morph_score))

        # 3. Style DNA match & AI Slop detection
        endings = Counter(_classify_ending(s) for s in sents)
        total_s = max(len(sents), 1)
        draft_endings = {k: round(endings[k] / total_s * 100, 1) for k in ("formal_sumnida", "polite_haeyo", "conversational_jyo_neyo", "noun_or_fragment")}
        targets = self.style_dna.get("endingTargetsPct", {})
        ending_drifts = []
        for k, label in [("formal_sumnida", "~습니다/합니다"), ("polite_haeyo", "~해요/했어요"), ("conversational_jyo_neyo", "~죠/네요"), ("noun_or_fragment", "명사형/캡션")]:
            t_info = targets.get(k, {"target": 25.0, "tolerance": 20.0})
            diff = round(draft_endings[k] - t_info["target"], 1)
            if abs(diff) > t_info.get("tolerance", 18.0):
                ending_drifts.append(f"{label}: 현재 {draft_endings[k]}% (벤치마크 {t_info['target']}%, 차이 {diff:+.1f}%p)")

        slop_hits = []
        for phrase in self.style_dna.get("aiSlopPhrases", []):
            if phrase in body or phrase in title:
                # extract short context
                idx = full_text.find(phrase)
                snippet = full_text[max(0, idx - 18) : min(len(full_text), idx + len(phrase) + 22)].replace("\n", " ")
                slop_hits.append({"phrase": phrase, "snippet": snippet})

        bench_vocab = {x["word"] for x in self.style_dna.get("fieldVocabularyTop25", [])}
        vocab_matched = sorted(bench_vocab & set(noun_counts.keys()))

        style_score = 100
        style_score -= min(40, len(slop_hits) * 12)
        style_score -= min(30, len(ending_drifts) * 10)
        if len(vocab_matched) < 4 and chars_no > 400:
            style_score -= 10
        style_score = max(0, min(100, style_score))

        # 4. Internal cannibalization & Homepage similarity
        N = max(len(self.blog_docs), 1)
        d_toks = Counter(_word_tokens(full_text))
        d_vec = {}
        d_norm_sq = 0.0
        for t, tf in d_toks.items():
            idf = math.log((N + 1) / (self.df.get(t, 0) + 1)) + 1.0
            w = (1.0 + math.log(tf)) * idf
            d_vec[t] = w
            d_norm_sq += w * w
        d_norm = math.sqrt(d_norm_sq) if d_norm_sq > 0 else 1.0
        d_cg4 = _char_ngrams(body, 4)
        d_cg6 = _char_ngrams(body, 6)
        d_sh3 = _word_shingles(body, 3)

        internal_matches = []
        for bd in self.blog_docs:
            if editing_log_no and bd["logNo"] == editing_log_no:
                continue
            v1, v2 = (d_vec, bd["vec"]) if len(d_vec) <= len(bd["vec"]) else (bd["vec"], d_vec)
            dot = sum(w * v2[t] for t, w in v1.items() if t in v2)
            cos = dot / (d_norm * bd["norm"])
            j4 = _jaccard(d_cg4, bd["cg4"])
            sim = max(cos, j4)
            if sim >= 0.22:
                shared_phrases = sorted(d_sh3 & bd["sh3"])[:4]
                internal_matches.append({
                    "logNo": bd["logNo"],
                    "title": bd["title"],
                    "addDate": bd["addDate"],
                    "similarityPct": round(sim * 100, 1),
                    "cosinePct": round(cos * 100, 1),
                    "ngram4Pct": round(j4 * 100, 1),
                    "flagged": sim >= 0.35,
                    "sharedPhrases": shared_phrases,
                })
        internal_matches.sort(key=lambda x: x["similarityPct"], reverse=True)
        top_internal = internal_matches[:5]
        max_int_pct = top_internal[0]["similarityPct"] if top_internal else 0.0

        hp_matches = []
        for hd in self.hp_docs:
            c6 = _containment(d_cg6, hd["cg6"])
            c3 = _containment(d_sh3, hd["sh3"])
            sim = max(c6, c3)
            if sim >= 0.10:
                shared = sorted(d_sh3 & hd["sh3"])[:4]
                hp_matches.append({
                    "source": hd["source"],
                    "similarityPct": round(sim * 100, 1),
                    "flagged": sim >= 0.20,
                    "sharedPhrases": shared,
                })
        hp_matches.sort(key=lambda x: x["similarityPct"], reverse=True)
        top_hp = hp_matches[:3]
        max_hp_pct = top_hp[0]["similarityPct"] if top_hp else 0.0

        sim_score = 100
        if max_int_pct >= 50:
            sim_score -= 50
        elif max_int_pct >= 35:
            sim_score -= 30
        elif max_int_pct >= 28:
            sim_score -= 10
        if max_hp_pct >= 25:
            sim_score -= 40
        elif max_hp_pct >= 20:
            sim_score -= 25
        sim_score = max(0, min(100, sim_score))

        # 5. Woojin 5-Penalty Blocker (SSOT: config/woojin_quality_rules.json + style_dna fallback)
        penalties = []
        p_cfg = self.style_dna.get("woojinFivePenalties", {})
        q_rules = load_quality_rules()

        # 5-1 Typos (unified 7 standard brand/spelling rules + legacy typos)
        typo_hits = [f"`{h['wrong']}` → `{h['right']}`" for h in detect_typos(full_text, q_rules)]
        if "  " in title:
            typo_hits.append("제목 내 연속 공백(2칸 이상)")
        if typo_hits:
            penalties.append({"category": "① 오타/띄어쓰기", "severity": "HIGH", "detail": ", ".join(typo_hits)})

        # 5-2 Legacy banned Dongnae/CTA phrases
        banned_legacy = list(dict.fromkeys(
            (q_rules.get("bannedLegacyPhrases") or []) + (p_cfg.get("bannedLegacyPhrases") or [])
        ))
        legacy_hits = [p for p in banned_legacy if p in full_text]
        if legacy_hits:
            penalties.append({"category": "② 구 복붙/동래점 문구", "severity": "HIGH", "detail": "제거 필요: " + ", ".join(legacy_hits)})

        # 5-3 Title length > 45 or delimiters >= 3
        t_len = len(title)
        t_delims = title.count(",") + title.count("|") + title.count("ㅣ") + title.count("(") + title.count("[")
        t_warns = []
        if t_len > 45:
            t_warns.append(f"제목 길이 {t_len}자 (권장 45자 이하)")
        if t_delims >= 3:
            t_warns.append(f"구분자(쉼표·괄호·파이프) {t_delims}개 과다 (권장 2개 이하)")
        if t_warns:
            penalties.append({"category": "③ 제목 과밀", "severity": "MEDIUM", "detail": " / ".join(t_warns)})

        # 5-4 Commercial cliches
        cliches = list(dict.fromkeys(
            (q_rules.get("commercialCliches") or []) + (p_cfg.get("commercialCliches") or [])
        ))
        comm_title = [c for c in cliches if c in title]
        comm_body = [c for c in cliches if c in body and c not in comm_title]
        if comm_title or comm_body:
            parts = []
            if comm_title:
                parts.append(f"제목: {', '.join(comm_title)}")
            if comm_body:
                parts.append(f"본문: {', '.join(comm_body[:5])}")
            penalties.append({"category": "④ 상업 상투어", "severity": "HIGH" if comm_title else "MEDIUM", "detail": " | ".join(parts)})

        # 5-5 External links >= 3 (exclude embedded markdown images ![...](url) & localhost image previews)
        body_without_md_imgs = re.sub(r"!\[[^\]]*\]\([^)\s]+\)", "", body)
        ext_urls = re.findall(r"https?://[^\s<>\"'()]+", body_without_md_imgs)
        ext_non_self = [
            u for u in ext_urls
            if "blog.naver.com/woojin0141" not in u.lower()
            and "127.0.0.1:" not in u.lower()
            and "localhost:" not in u.lower()
        ]
        if len(ext_non_self) >= 3:
            penalties.append({"category": "⑤ 외부링크 과다", "severity": "HIGH", "detail": f"외부 URL {len(ext_non_self)}개 감지 (권장 1~2개 이하)"})

        # 5-6 Duplicate / repeated business-card banner image check (C-Rank / D.I.A.+ image hygiene)
        embedded_img_urls = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", body)
        if embedded_img_urls:
            banner_hits = [
                u for u in embedded_img_urls
                if any(tok in u.lower() for tok in ("banner", "명함", "namecard", "business_card", "event_promo"))
            ]
            if banner_hits:
                penalties.append({
                    "category": "⑥ 반복 명함·배너 이미지 주의",
                    "severity": "MEDIUM",
                    "detail": "하단 고정 명함/이벤트 배너 이미지는 중복 감점 원인이 됩니다. 텍스트 안내로 교체하세요.",
                })
            try:
                c_img = get_conn()
                used_set = {
                    str(r["photo_url"]).strip()
                    for r in c_img.execute("SELECT photo_url FROM blog_used_photos").fetchall()
                }
                c_img.close()
                reused = [u for u in embedded_img_urls if u.strip() in used_set]
                if reused:
                    penalties.append({
                        "category": "⑥ 기존 블로그 중복 사진 감지",
                        "severity": "MEDIUM",
                        "detail": f"다른 블로그 글에 이미 사용한 사진 {len(reused)}장 포함 — 미사용 실사 컷으로 교체를 권장합니다.",
                    })
            except Exception:
                pass

        penalty_score = max(0, 100 - sum(25 if x["severity"] == "HIGH" else 12 for x in penalties))

        # 6. Safe A/B/C CTA Rotation & 3+3+2 Tags
        conn = get_conn()
        row = conn.execute("SELECT value FROM settings WHERE key='next_cta_rotation'").fetchone()
        conn.close()
        next_rot = cta_rotation or (row["value"] if row else "A")
        templates = self.style_dna.get("ctaRotationTemplates", [])
        chosen_tpl = next((t for t in templates if t["id"] == next_rot), templates[0] if templates else {"id": "A", "name": "A형", "body": ""})
        deeplink = self._pick_deeplink(full_text)
        tags_332 = self._generate_332_tags(title, body, target_keyword)

        full_cta_draft = f"{chosen_tpl['body']}\n\n▶ {deeplink['label']}: {deeplink['url']}\n\n{tags_332['hashtagLine']}"

        # Overall score (weighted)
        overall_score = round(
            spec_score * 0.20
            + morph_score * 0.15
            + style_score * 0.20
            + sim_score * 0.25
            + penalty_score * 0.20,
            1,
        )
        if overall_score >= 85 and not any(x["severity"] == "HIGH" for x in penalties) and max_int_pct < 35 and max_hp_pct < 20:
            verdict = "발행 적합 (PASS)"
            verdict_code = "PASS"
        elif overall_score >= 65 and max_int_pct < 45 and max_hp_pct < 25:
            verdict = "일부 보정 후 발행 권장 (WARN)"
            verdict_code = "WARN"
        else:
            verdict = "수정 필수 — 감점/유사문서 위험 (FAIL)"
            verdict_code = "FAIL"

        # Actionable suggestions list
        suggestions = []
        if char_status != "적정":
            suggestions.append(f"본문 공백제외 글자수({chars_no:,}자)를 벤치마크 권장 구간(2,200~3,700자)에 맞춰 조정하세요.")
        if img_status != "적정":
            suggestions.append(f"사진 수({img_cnt}장)를 20~40장 범위로 맞추고 사진당 75~115자 설명을 배치하세요.")
        for p in penalties:
            suggestions.append(f"[{p['category']}] {p['detail']}")
        if slop_hits:
            suggestions.append(f"AI 상투어 {len(slop_hits)}건({', '.join(x['phrase'] for x in slop_hits[:4])})을 현장 실무 표현으로 교체하세요.")
        if max_int_pct >= 35:
            suggestions.append(f"기존 글 `{top_internal[0]['logNo']}`({top_internal[0]['title'][:28]})과 {max_int_pct}% 겹칩니다. 도입·공정 설명과 소제목을 차별화하세요.")
        if max_hp_pct >= 20:
            suggestions.append(f"공식 홈페이지(`{top_hp[0]['source']}`)와 {max_hp_pct}% 유사합니다. 블로그는 현장 스토리·구어체 중심으로 재구성하세요.")
        if overstuffed:
            suggestions.append(f"키워드 과밀 주의: {', '.join(x['word']+'('+str(x['count'])+'회)' for x in overstuffed[:3])} 반복 횟수를 줄이세요.")
        if not suggestions:
            suggestions.append("모든 핵심 지표가 우진 상위 노출 기준에 부합합니다. 제안된 로테이션 하단 CTA와 3+3+2 태그를 적용해 발행하세요.")

        # Build Naver Blog publish-ready copy text (auto-cleans old typo tags / Dongnae line / trailing hashtag block)
        cleaned_lines = []
        auto_cleaned_notes = []
        for ln in (body or "").splitlines():
            s_ln = ln.strip()
            if "동래점" in s_ln:
                auto_cleaned_notes.append("구 동래점 안내 문구 제거")
                continue
            if s_ln.startswith("#") and len(re.findall(r"#[0-9A-Za-z가-힣_]+", s_ln)) >= 2:
                auto_cleaned_notes.append("기존 하단 해시태그 블록을 3+3+2 가변 태그로 교체")
                continue
            fixed_ln, fix_notes = apply_typo_fixes(ln, q_rules)
            auto_cleaned_notes.extend(fix_notes)
            if "인테리 " in fixed_ln:
                fixed_ln = fixed_ln.replace("인테리 ", "인테리어 ")
                auto_cleaned_notes.append("오타 자동교정: 인테리 → 인테리어")
            cleaned_lines.append(fixed_ln)
        cleaned_body = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned_lines)).strip()
        publish_ready_text = f"{cleaned_body}\n\n---\n\n{full_cta_draft}".strip() if cleaned_body else full_cta_draft
        auto_cleaned_notes = list(dict.fromkeys(auto_cleaned_notes))

        return {
            "overallScore": overall_score,
            "verdict": verdict,
            "verdictCode": verdict_code,
            "morphEngine": self.morph_engine,
            "corpusCounts": {
                "blogDocs": len(self.blog_docs),
                "homepageDocs": len(self.hp_docs),
            },
            "scores": {
                "specReadability": spec_score,
                "morpheme": morph_score,
                "styleDna": style_score,
                "uniqueness": sim_score,
                "fivePenalties": penalty_score,
            },
            "spec": {
                "charCountWithSpace": chars_with,
                "charCountNoSpace": chars_no,
                "wordCount": len(words),
                "sentenceCount": len(sents),
                "paragraphCount": len(paras),
                "avgParaChars": avg_para_chars,
                "imageCount": img_cnt,
                "charsPerImage": cpi,
                "charStatus": char_status,
                "imgStatus": img_status,
                "cpiStatus": cpi_status,
                "externalLinkCount": len(ext_non_self),
                "titleLength": t_len,
                "titleDelimiters": t_delims,
            },
            "morpheme": {
                "engine": self.morph_engine,
                "totalNouns": len(nouns),
                "uniqueNouns": len(noun_counts),
                "diversityPct": unique_ratio,
                "top20Nouns": top20_nouns,
                "targetKeyword": target_keyword,
                "targetKeywordCount": kw_count,
                "targetTokenCounts": kw_token_counts,
                "overstuffed": overstuffed,
            },
            "styleDna": {
                "draftEndingRatios": draft_endings,
                "benchmarkEndingRatios": self.style_dna.get("endingRatiosPct", {}),
                "endingDrifts": ending_drifts,
                "aiSlopHits": slop_hits,
                "matchedFieldVocab": vocab_matched,
                "matchedFieldVocabCount": len(vocab_matched),
            },
            "similarity": {
                "maxInternalPct": max_int_pct,
                "internalFlagged": max_int_pct >= 35,
                "internalMatches": top_internal,
                "maxHomepagePct": max_hp_pct,
                "homepageFlagged": max_hp_pct >= 20,
                "homepageMatches": top_hp,
            },
            "penalties": penalties,
            "ctaSuggestion": {
                "rotationId": chosen_tpl["id"],
                "rotationName": chosen_tpl["name"],
                "allRotations": templates,
                "ctaBody": chosen_tpl["body"],
                "deepLink": deeplink,
                "tags332": tags_332,
                "fullCopyText": full_cta_draft,
                "publishReadyText": publish_ready_text,
                "autoCleanedNotes": auto_cleaned_notes,
            },
            "suggestions": suggestions,
        }
