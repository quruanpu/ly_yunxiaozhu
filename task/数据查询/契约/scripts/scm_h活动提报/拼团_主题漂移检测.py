# -*- coding: utf-8 -*-
"""
活动提报 · 漂移检测 + 自进化 + 账号自适应（不写线上业务数据，只写本地运行时基线/报告；可反复运行）。

设计原则：不硬编码任何活动主题。基线按账号隔离，换账号自动识别建档案，不误报为漂移。

三层闭环：
  检测层：主题/分类/字典/模板变化
  诊断层：区分「换账号」「同账号主题更新」「字段改版」
  自愈层：--evolve 输出可执行引导，按账号更新基线与能力档案

用法（从技能根执行）：
    python -S task/数据查询/契约/scripts/scm_h活动提报/拼团_主题漂移检测.py
    python -S task/数据查询/契约/scripts/scm_h活动提报/拼团_主题漂移检测.py --evolve
    python -S task/数据查询/契约/scripts/scm_h活动提报/拼团_主题漂移检测.py --account <账号>
    python -S task/数据查询/契约/scripts/scm_h活动提报/拼团_主题漂移检测.py --accept-baseline

退出码：0=无漂移；2=有漂移/新账号需初始化；1=查询失败
"""
import os, json, io, sys, argparse, importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent.parent                       # task/数据查询/契约
QUERY_ENGINE = CONTRACT.parent / "查询引擎"          # 公共底层（唯一）
ROOT = CONTRACT.parents[2]                          # 技能根
sys.path.insert(0, str(QUERY_ENGINE))
sys.path.insert(0, str(ROOT))
import 执行器核心 as core                            # noqa: E402
from resources import paths                         # noqa: E402  统一用户区路径权威

# 运行时产物入统一用户区：基线/能力档案属持久数据，报告/引导属可再生缓存
# 路径经唯一权威 paths.py（不经过基础.py 中转）
SNAP_ROOT = paths.index_dir() / "baseline" / "活动提报"
OUT = paths.cache_dir() / "活动提报"
LOGIN = CONTRACT / "auth" / "scm_0登录器.py"

KEY_FIELDS = ["id", "title", "themeType", "themeCategory", "isClinic", "isBulkPurchase",
              "accessNewFlag", "priceAutoRule", "drugIds", "busiScopeIds",
              "applyEndDate", "editEndDate", "beginDate", "endDate", "crowfund", "timeRangeList"]
DYNAMIC_FIELDS = ["describe", "drugIds", "accessNewFlag", "busiScopeIds",
                  "priceAutoRule", "minTotalPrice", "maxTotalPrice",
                  "minMinAmount", "maxMinAmount", "timeRangeList",
                  "url", "wholeSaleUrl", "nightGroupUrl", "nightGroupWsUrl",
                  "needNewTemplate", "showBlackAreaGroup"]


def load_identity(want_account=None):
    """从登录器凭证门面读账号身份（只读，不触发登录）。返回 account/provider_id/provider_name。

    与执行器 ACCOUNT_TYPE="自营" 同源：默认按权限类型取归档凭证；显式 --account 读指定归档。
    """
    spec = importlib.util.spec_from_file_location("scm_login", LOGIN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cred = mod.load_credential(want_account) if want_account else mod.load_credential_by_type("自营")
    account = str(cred.get("account") or "")
    provider_id = str(cred.get("provider_id") or cred.get("provider_info", {}).get("provider_id") or "")
    if not account or not provider_id or provider_id == "None":
        raise ValueError("凭证缺少 account/provider_id，无法确定账号身份；请重新登录")
    return {"account": account, "provider_id": provider_id,
            "provider_name": str(cred.get("provider_name") or account)}, cred


def make_cred(cred_obj):
    """把登录器凭证转成 core.send 需要的 cred 结构（token 解析复用核心，避免口径分叉）。"""
    return {"cookies": cred_obj.get("cookies") or {},
            "headers": cred_obj.get("headers") or {},
            "token": core.token_of(cred_obj, "scm"),
            "provider_id": cred_obj.get("provider_id"),
            "provider_id_m": cred_obj.get("provider_id_m")}


def snap_path(identity):
    """基线按账号隔离：账号基线/{account}_{provider_id}/"""
    d = os.path.join(str(SNAP_ROOT), f"{identity['account']}_{identity['provider_id']}")
    return d, os.path.join(d, "主题基线.json"), os.path.join(d, "账号能力档案.json")


def post(path, body, cred):
    return (core.send("POST", "https://scm.ysbang.cn" + path, body, cred, "json", 60, True, system="scm").get("json") or {})


def slim(themes):
    return {str(t.get("id")): {k: t.get(k) for k in KEY_FIELDS} for t in themes}


def parse_describe(html):
    import re as _re
    if not html:
        return {"text": "", "links": []}
    text = _re.sub(r"<[^>]+>", "", str(html)).replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">")
    links = [{"text": _re.sub(r"<[^>]+>", "", m.group(2)).strip(), "href": m.group(1)}
             for m in _re.finditer(r'<a[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', str(html), _re.S | _re.I)]
    return {"text": text[:500], "links": links}


def evolve_guide(theme_id, theme_title, cred):
    """对新主题调 beforeAddToGroupWsAct，生成可执行适配引导。"""
    j = post("/scm-goods/drug/beforeAddToGroupWsAct", {"themeId": int(theme_id)}, cred)
    d = j.get("data") or {}
    info = d.get("themeInfo") or {}
    dyn = {k: info.get(k) if k in info else d.get(k) for k in DYNAMIC_FIELDS}
    types = []
    if dyn.get("describe"):
        parsed = parse_describe(dyn["describe"])
        dyn["describe_parsed"] = parsed
        types.append(f"自定义说明HTML：规则文字{len(parsed['text'])}字、链接{len(parsed['links'])}个（按文字调整备注/价格）")
    if dyn.get("drugIds") or dyn.get("accessNewFlag") == 1:
        types.append("指定商品：调 exportThemeDrug/v100 {id,providerId} 下载清单，只提报清单内商品")
    if dyn.get("busiScopeIds"):
        types.append("品类范围：核对商品经营范围")
    if dyn.get("priceAutoRule"):
        types.append(f"价格规则码={dyn['priceAutoRule']}：读 describe 文字 + 区间字段判断，不套前端码制")
    if dyn.get("timeRangeList"):
        types.append("参与时间段：从 timeRangeList 取选项与 timeRangeId")
    if dyn.get("needNewTemplate"):
        types.append("新模板：先走 iBGCheckIsNewTemplate / iBGTemplateChangeOldToNew")
    if not types:
        types.append("无动态内容：按标准流程提报")
    return {"theme_id": int(theme_id), "title": theme_title, "dynamic_fields": dyn,
            "content_types": types,
            "template_urls": {k: d.get(k) for k in ("url", "wholeSaleUrl", "nightGroupUrl", "nightGroupWsUrl")},
            "next_steps": [
                "1. 按 content_types 处理动态内容（describe读规则、指定商品下载清单、区间校验）",
                "2. 模板URL从 template_urls 取，下载后解析非空列头（不写死列数/Sheet名）",
                "3. 用 活动提报_拼团执行器.py 的 beforeAddToGroupWs / importBatchGroupWs 走预检预览",
                "4. 提交 body 的 importType/addType 用 Playwright 监听真实请求获取，不用前端映射表推算",
                "5. 把新组合类型补进 活动提报_拼团.md，如需新接口则补进 活动提报_拼团执行器.py 的 ACTIONS",
                "6. 确认后运行本脚本 --accept-baseline 刷新当前账号基线",
            ]}


def build_capability(d, current):
    """能力档案：该账号实际可见分类/门控/字典规模——全部动态，不硬编码。"""
    labels = current.get("labels") or []
    themes = d.get("allThemes") or []
    return {
        "account_visible_tabs": [{"value": g.get("value"), "label": g.get("label"),
                                  "二级数": len(g.get("labelList") or [])} for g in labels],
        "theme_count": len(themes),
        "theme_types_present": sorted({str(t.get("themeType")) for t in themes if t.get("themeType") is not None}),
        "recommend_count": len(d.get("recommendThemes") or []),
        "flags_present": {k: sorted({str(t.get(k)) for t in themes if t.get(k) is not None})
                          for k in ("isClinic", "isBulkPurchase", "accessNewFlag", "crowfund")
                          if any(t.get(k) is not None for t in themes)},
        "priced_rule_codes": sorted({str(t.get("priceAutoRule")) for t in themes if t.get("priceAutoRule") is not None}),
        # 字段改版诊断：字段全集快照，新增/消失字段即视为接口结构变化
        "theme_field_set": sorted({k for t in themes for k in (t.keys() or [])}),
        # 动态内容摘要：describe长度/URL指纹，规则或模板改版时检出（不存全文，避免漂移检测依赖内容细节）
        "theme_dynamic_fingerprint": {
            str(t.get("id")): {"describe_len": len(str(t.get("describe") or "")),
                               "url": t.get("url"), "wholeSaleUrl": t.get("wholeSaleUrl")}
            for t in themes if t.get("id") is not None and (t.get("describe") or t.get("url") or t.get("wholeSaleUrl"))
        },
    }


def main():
    ap = argparse.ArgumentParser(description="活动提报漂移检测+自进化+账号自适应")
    ap.add_argument("--evolve", action="store_true", help="检测并对新主题生成适配引导")
    ap.add_argument("--account", help="指定账号（多账号归档时）")
    ap.add_argument("--accept-baseline", action="store_true", help="确认后刷新当前账号基线")
    args = ap.parse_args()

    try:
        identity, cred_obj = load_identity(args.account)
    except Exception as e:
        print(f"[失败] 读取账号身份失败：{str(e)[:120]}；请先登录"); return 1
    cred = make_cred(cred_obj)
    print(f"[账号] {identity['account']} / provider_id={identity['provider_id']} / {identity['provider_name']}")

    j = post("/scm-goods/theme/getAllUsefulGroupThemes", {}, cred)
    d = j.get("data") or {}
    cur = d.get("allThemes") or []
    labels = d.get("themeLabelListOutModels") or []
    if not cur:
        print("[失败] 未取到主题，可能登录过期；请运行 auth/scm_0登录器.py --reuse"); return 1

    current = {"count": len(cur), "themes": slim(cur),
               "labels": [{"value": g.get("value"), "label": g.get("label"),
                           "labelList": [{"value": l.get("value"), "label": l.get("label")} for l in (g.get("labelList") or [])]}
                          for g in labels]}

    adir, snap, capfile = snap_path(identity)
    os.makedirs(adir, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)  # 自进化引导文件写前确保目录存在
    capability = build_capability(d, current)
    # 诊断层：能力改版检测（字段集/规则码/门控标记/分类变化）——纳入 drift，避免漏检
    capability_drift = {}
    if os.path.exists(capfile):
        prev_cap = json.load(io.open(capfile, encoding="utf-8"))
        pf = set(prev_cap.get("theme_field_set") or [])
        cf = set(capability.get("theme_field_set") or [])
        if pf and (cf - pf or pf - cf):
            capability_drift["字段改版"] = {"新增": sorted(cf - pf), "消失": sorted(pf - cf)}
            print(f"[字段改版] 新增 {sorted(cf - pf)}；消失 {sorted(pf - cf)}")
        for ck in ("priced_rule_codes", "flags_present", "account_visible_tabs", "theme_types_present", "theme_dynamic_fingerprint"):
            if prev_cap.get(ck) != capability.get(ck):
                capability_drift[ck] = {"旧": prev_cap.get(ck), "新": capability.get(ck)}
                print(f"[能力改版] {ck}: {str(prev_cap.get(ck))[:60]} -> {str(capability.get(ck))[:60]}")
                if ck == "theme_dynamic_fingerprint":
                    print("[处理] describe/模板URL变化：重跑 --evolve 深挖该主题，按新规则更新文档与执行器")
        # 备份旧档案，保留待处理状态
        if capability_drift:
            with io.open(capfile + ".bak", "w", encoding="utf-8") as f:
                json.dump(prev_cap, f, ensure_ascii=False, indent=1)
            print("[处理] 新字段/规则/分类需补进文档与执行器，确认后再刷新基线")
    elif os.path.exists(snap):
        # 有基线但无档案（旧版升级）：视为需建档，不误报主题漂移
        print("[能力档案补建] 检测到基线存在但无能力档案，已补建")
    with io.open(capfile, "w", encoding="utf-8") as f:
        json.dump(capability, f, ensure_ascii=False, indent=1)

    if not os.path.exists(snap):
        with io.open(snap, "w", encoding="utf-8") as f:
            json.dump(current, f, ensure_ascii=False, indent=1)
        print(f"[新账号建档] 已为该账号建立基线 {len(cur)} 主题 + 能力档案（不误报为漂移）")
        print(f"  基线: {snap}\n  能力档案: {capfile}")
        return 2  # 需初始化确认

    base = json.load(io.open(snap, encoding="utf-8"))
    bid, cid = base["themes"], current["themes"]
    added = sorted(set(cid) - set(bid))
    removed = sorted(set(bid) - set(cid))
    changed = []
    for tid in sorted(set(cid) & set(bid)):
        diffs = {k: {"旧": bid[tid].get(k), "新": cid[tid].get(k)} for k in KEY_FIELDS if bid[tid].get(k) != cid[tid].get(k)}
        if diffs:
            changed.append({"id": tid, "title": cid[tid].get("title"), "diffs": diffs})
    label_changed = base.get("labels") != current.get("labels")

    print(f"主题数：基线 {base.get('count')} -> 当前 {current['count']}")
    print(f"新增 {len(added)}：{[cid[i].get('title') for i in added]}")
    print(f"减少 {len(removed)}：{[bid[i].get('title') for i in removed]}")
    print(f"字段变化 {len(changed)}：{[c['title'] for c in changed]}")
    print(f"分类标签变化：{'是' if label_changed else '否'}")

    drift = bool(added or removed or changed or label_changed or capability_drift)
    report = {"账号": identity, "基线主题数": base.get("count"), "当前主题数": current["count"],
              "新增": [cid[i] for i in added], "减少": [bid[i] for i in removed],
              "字段变化": changed, "分类标签变化": label_changed,
              "能力改版": capability_drift,
              "当前分类标签": current["labels"]}

    if drift and args.evolve and added:
        guides = []
        for tid in added:
            print(f"[自进化] 深挖新主题 {tid} {cid[tid].get('title')} ...")
            guides.append(evolve_guide(tid, cid[tid].get("title"), cred))
        report["自进化引导"] = guides
        gp = os.path.join(str(OUT), "拼团_自进化引导.json")
        with io.open(gp, "w", encoding="utf-8") as f:
            json.dump(guides, f, ensure_ascii=False, indent=1)
        print(f"[自进化引导] 已生成 {len(guides)} 份 -> {gp}")
        for g in guides:
            print(f"  主题 {g['theme_id']} 动态类型 {len(g['content_types'])} 类")
            for t in g["content_types"]:
                print("    -", t[:70])

    with io.open(os.path.join(str(OUT), "拼团_漂移检测报告.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)

    if drift:
        print("[有漂移] 按自进化引导更新文档/执行器后再操作")
        if args.accept_baseline and args.evolve:
            print("[拒绝刷新] --accept-baseline 与 --evolve 不能同轮：本轮刚生成引导，未更新文档/执行器前刷新会吞掉漂移。请分两步：先 --evolve 处理，再单独 --accept-baseline")
            return 2
        if args.accept_baseline:
            backup = snap + ".bak"
            with io.open(backup, "w", encoding="utf-8") as f:
                json.dump(base, f, ensure_ascii=False, indent=1)
            with io.open(snap, "w", encoding="utf-8") as f:
                json.dump(current, f, ensure_ascii=False, indent=1)
            print(f"[基线已刷新] 旧基线备份至 {backup}")
            print("[验证要求] 请立即重跑本脚本确认退出码=0（漂移已闭环），否则回滚 .bak")
        else:
            print("[提示] 当前账号基线未改动。确认后 --accept-baseline 刷新")
        return 2
    print("[无漂移] 当前账号文档与执行器仍适用")
    return 0


if __name__ == "__main__":
    sys.exit(main())
