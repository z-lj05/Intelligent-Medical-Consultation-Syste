"""Rerank 开/关 A/B 对比评测

用法（容器内）：
    docker exec app-app python scripts/eval_rerank_ab.py

做法：同一批「有标准答案」的分诊查询，各跑两遍——
一遍 rerank=False（纯 RRF 融合），一遍 rerank=True（加一层 gte-rerank-v2 精排），
比较「正确科室的段落排在第几」和「单次耗时」。

为什么用"正确段落的排名"当指标而不是相似度分数：
两套排序的分数量纲不同（RRF 是 1/(K+rank) 累加、rerank 是模型给的相关性分），
分数没法直接比；但**正确的东西排第几**是同一把尺子。

注意：这里显式传 rerank=True/False，**不受 settings.RAG_RERANK_ENABLED 影响**——
评测要能强制指定，否则线上开关一改，历史评测结果就不可复现了。
"""
import asyncio
import time

from app.db.session import async_session
from app.services.common import rag_service

# (查询, 期望命中的小节名)
CASES = [
    ("胸口压榨性疼痛，向左肩和下颌放射，出大汗", "胸痛"),
    ("心慌，发作时眼前发黑、差点晕倒", "心悸"),
    ("夜里不能平躺睡觉，双下肢浮肿", "水肿"),
    ("咳嗽超过两周没好，还带血丝", "咳嗽"),
    ("突然喘不上气，嘴唇发紫", "呼吸困难"),
    ("儿童发烧还咳嗽，该挂什么科", "发热伴呼吸道症状"),
    ("右下腹疼痛，按下去松手更疼", "腹痛"),
    ("呕血，呕吐物像咖啡渣一样", "恶心呕吐"),
    ("拉肚子拉得口干尿少、浑身没劲", "腹泻"),
    ("突然剧烈头痛，像爆炸一样，还吐了", "头痛"),
    ("一侧手脚突然没力气，说话也不清楚", "肢体麻木或无力"),
    ("长期反酸烧心，上腹不舒服", "反酸烧心"),
]

TOP_K = 3


def _section_of(chunk) -> str:
    """从 chunk_metadata 里取小节名（section_title 形如 '源文档 / 大科 / 小节'）"""
    meta = chunk.chunk_metadata or {}
    return str(meta.get("section_title", "")).split("/")[-1].strip()


async def run_one(db, query: str, expect: str, rerank: bool) -> dict:
    diag: dict = {}
    t0 = time.monotonic()
    chunks = await rag_service.search(
        db, query, top_k=TOP_K, source_type="分诊指引",
        rerank=rerank,               # 显式指定，不受线上开关影响
        agent_type="rerank_ab_eval",
        log_query=False,             # 评测不写线上监控日志
        diagnostics=diag,
    )
    cost_ms = (time.monotonic() - t0) * 1000
    ranks = [i + 1 for i, c in enumerate(chunks) if _section_of(c) == expect]
    return {
        "rank": ranks[0] if ranks else None,       # 正确段落落在第几（None = 前 3 没命中）
        "hit": bool(ranks),
        "ms": cost_ms,
        "top1": _section_of(chunks[0]) if chunks else "-",
        "applied": diag.get("rerank_applied"),
        "fallback": diag.get("rerank_fallback"),
    }


async def main() -> None:
    async with async_session() as db:
        print(f"{'查询':<24}{'期望':<12}{'RRF排名':<9}{'Rerank排名':<10}{'RRF耗时':<9}{'Rerank耗时'}")
        print("-" * 82)

        stats = {"off_hit": 0, "on_hit": 0, "off_ms": 0.0, "on_ms": 0.0,
                 "rrf_first": 0, "rerank_first": 0, "changed": 0,
                 "applied": 0, "fallback": 0}
        for query, expect in CASES:
            off = await run_one(db, query, expect, rerank=False)
            on = await run_one(db, query, expect, rerank=True)

            stats["off_hit"] += off["hit"]
            stats["on_hit"] += on["hit"]
            stats["off_ms"] += off["ms"]
            stats["on_ms"] += on["ms"]
            stats["rrf_first"] += (off["rank"] == 1)
            stats["rerank_first"] += (on["rank"] == 1)
            stats["changed"] += (off["rank"] != on["rank"])
            stats["applied"] += bool(on["applied"])
            stats["fallback"] += bool(on["fallback"])

            print(f"{query[:22]:<24}{expect:<12}"
                  f"{str(off['rank'] or '未命中'):<9}{str(on['rank'] or '未命中'):<10}"
                  f"{off['ms']:.0f}ms{'':<4}{on['ms']:.0f}ms")

        n = len(CASES)
        print("-" * 82)
        print(f"top{TOP_K} 命中率      RRF {stats['off_hit']}/{n}    →    Rerank {stats['on_hit']}/{n}")
        print(f"排在第 1 位         RRF {stats['rrf_first']}/{n}    →    Rerank {stats['rerank_first']}/{n}")
        print(f"排名发生变化的查询数 {stats['changed']}/{n}")
        print(f"平均单次耗时        RRF {stats['off_ms']/n:.0f}ms  →    Rerank {stats['on_ms']/n:.0f}ms"
              f"   （+{(stats['on_ms']-stats['off_ms'])/n:.0f}ms/次）")
        # 不变量断言：rerank=True 的每一轮都必须**真的调用了精排**。
        # 它失败时会静默回退到 RRF（只记一行 warning），如果不查，"Rerank 排名"这一列
        # 其实是 RRF 的数——评测结果就是假的。所以这里必须显式验证，不能只打印一句想当然的话。
        assert stats["applied"] == n, (
            f"只有 {stats['applied']}/{n} 次真正走了 rerank，"
            f"{stats['fallback']} 次静默降级回了 RRF —— 本表 Rerank 列不可信"
        )
        print(f"\n不变量检查 ✓ rerank 生效 {stats['applied']}/{n} 次，静默降级 {stats['fallback']} 次")


if __name__ == "__main__":
    asyncio.run(main())
