from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "top_reviews_per_business.parquet"
OUTPUT_DIR = ROOT / "hasil_analisis"
OUTPUT_DIR.mkdir(exist_ok=True)

TOPIC_PATTERNS = {
    "Layanan/staf": r"\b(?:service|staff|employee|waiter|waitress|server|rude|manager|customer service)\b",
    "Waktu tunggu": r"\b(?:wait|waiting|waited|delay|slow|line|hour|minutes?)\b",
    "Harga/tagihan": r"\b(?:price|prices|cost|expensive|cheap|bill|charge|charged|fee|fees|money)\b",
    "Kualitas produk": r"\b(?:quality|fresh|taste|tasted|tasty|broken|dirty|food|item|product)\b",
    "Kebersihan": r"\b(?:clean|dirty|filthy|hygiene|bathroom|sanitary)\b",
}

MANUAL_AUDIT_LABELS = {
    "gHjf2q9rZXyu9vF6sw-bvg": {"Layanan/staf", "Waktu tunggu", "Harga/tagihan", "Kualitas produk"},
    "af0qo7IhjyRgPePyaJ1Cxg": {"Layanan/staf", "Waktu tunggu"},
    "YxLTYoaQO3p1OaBBCc8JnA": {"Layanan/staf", "Waktu tunggu", "Harga/tagihan", "Kualitas produk"},
    "Pso2011vALRQ8crhM9nHeA": {"Layanan/staf", "Harga/tagihan", "Kualitas produk"},
    "Z1tcdNK8sQUb8wZmBYlocQ": {"Layanan/staf", "Kualitas produk"},
    "3rx99fZ_KHVABKIUWiw-Pg": {"Layanan/staf", "Waktu tunggu", "Kualitas produk"},
    "Qty5VrZQgbF_QlqbLN4jQw": {"Layanan/staf", "Harga/tagihan", "Kualitas produk"},
    "Ke-dP8nh53zJEma2UW1glQ": {"Kualitas produk"},
    "lOTHwWOkjAHMXj5YID3JWg": {"Waktu tunggu", "Kualitas produk", "Kebersihan"},
    "fGSrlV6bm_JMSUlFmjGo4w": {"Layanan/staf", "Harga/tagihan", "Kualitas produk", "Kebersihan"},
    "F0DGgARM8EVMha-MYCDZdA": {"Kebersihan"},
    "zB-Ausjvh2KJvuO-RxNKkw": {"Layanan/staf", "Waktu tunggu", "Kualitas produk"},
    "A8HaDE92GwoQls6az9oVtw": {"Layanan/staf", "Kualitas produk", "Kebersihan"},
    "SftRLlowzdYHf_V_X9CIsg": {"Layanan/staf", "Kebersihan"},
    "1ji18NwY2p9bImxbHWvhFQ": {"Layanan/staf", "Waktu tunggu"},
    "p9Oa6wdViL3B5IBKp5hSsw": {"Layanan/staf", "Waktu tunggu"},
}


def main():
    df = pq.read_table(DATA_PATH).to_pandas()
    df["year"] = df["date"].dt.year
    df["negative"] = df["stars"].le(2)
    df["positive"] = df["stars"].ge(4)
    text = df["text"].fillna("").str.lower()

    for name, pattern in TOPIC_PATTERNS.items():
        df[f"topic_{name}"] = text.str.contains(pattern, regex=True)

    total_interactions = int(df["total_interaction"].sum())
    top_n = round(len(df) * 0.1)
    concentration = df["total_interaction"].nlargest(top_n).sum() / total_interactions
    negative_share = df["negative"].mean()
    one_star_share = df["stars"].eq(1).mean()

    business = (
        df.groupby("business_id")
        .agg(
            review_count=("review_id", "size"),
            negative_count=("negative", "sum"),
            interaction_mean=("total_interaction", "mean"),
            interaction_total=("total_interaction", "sum"),
            latest_review=("date", "max"),
        )
        .reset_index()
    )
    business["negative_share"] = business["negative_count"] / business["review_count"]
    business["engagement_percentile"] = (
        business["interaction_mean"].rank(method="average", pct=True)
    )
    date_min, date_max = df["date"].min(), df["date"].max()
    date_span = max((date_max - date_min).total_seconds(), 1)
    business["recency_percentile"] = (
        (business["latest_review"] - date_min).dt.total_seconds() / date_span
    )
    business["risk_score"] = (
        0.50 * business["negative_share"]
        + 0.25 * business["engagement_percentile"]
        + 0.25 * business["recency_percentile"]
    )

    scenarios = {
        "baseline": (0.50, 0.25, 0.25),
        "negativity_heavy": (0.70, 0.20, 0.10),
        "engagement_heavy": (0.40, 0.35, 0.25),
        "freshness_heavy": (0.40, 0.20, 0.40),
    }
    for scenario, (w_neg, w_eng, w_recent) in scenarios.items():
        business[f"score_{scenario}"] = (
            w_neg * business["negative_share"]
            + w_eng * business["engagement_percentile"]
            + w_recent * business["recency_percentile"]
        )
    baseline_rank = business["score_baseline"].rank(ascending=False, method="min")
    stability_rows = []
    baseline_top10 = set(business.nlargest(10, "score_baseline")["business_id"])
    for scenario in scenarios:
        scenario_rank = business[f"score_{scenario}"].rank(ascending=False, method="min")
        top10 = set(business.nlargest(10, f"score_{scenario}")["business_id"])
        stability_rows.append(
            {
                "scenario": scenario,
                "spearman_rank_correlation": baseline_rank.corr(scenario_rank),
                "top_10_overlap_with_baseline": len(baseline_top10 & top10),
            }
        )
    pd.DataFrame(stability_rows).to_csv(OUTPUT_DIR / "stability_sensitivity.csv", index=False)

    theme_rows = []
    for name in TOPIC_PATTERNS:
        column = f"topic_{name}"
        neg_rate = df.loc[df["negative"], column].mean()
        pos_rate = df.loc[df["positive"], column].mean()
        theme_rows.append(
            {
                "topic": name,
                "negative_mention_rate": neg_rate,
                "positive_mention_rate": pos_rate,
                "difference_pp": (neg_rate - pos_rate) * 100,
                "negative_mentions": int((df["negative"] & df[column]).sum()),
                "positive_mentions": int((df["positive"] & df[column]).sum()),
            }
        )
    themes = pd.DataFrame(theme_rows).sort_values("negative_mention_rate", ascending=False)
    themes.to_csv(OUTPUT_DIR / "topic_mentions.csv", index=False)

    audit = df[df["review_id"].isin(MANUAL_AUDIT_LABELS)].copy()
    audit_rows = []
    for _, row in audit.iterrows():
        manual_topics = MANUAL_AUDIT_LABELS[row["review_id"]]
        for name in TOPIC_PATTERNS:
            matched = bool(row[f"topic_{name}"])
            manually_present = name in manual_topics
            audit_rows.append(
                {
                    "review_id": row["review_id"],
                    "stars": row["stars"],
                    "topic": name,
                    "manual_topic_present": manually_present,
                    "keyword_match": matched,
                    "match": manually_present == matched,
                }
            )
    audit_frame = pd.DataFrame(audit_rows)
    audit_frame.to_csv(OUTPUT_DIR / "manual_topic_audit.csv", index=False)
    audit_summary = []
    for name, group in audit_frame.groupby("topic", sort=False):
        tp = int((group["manual_topic_present"] & group["keyword_match"]).sum())
        fp = int((~group["manual_topic_present"] & group["keyword_match"]).sum())
        fn = int((group["manual_topic_present"] & ~group["keyword_match"]).sum())
        audit_summary.append(
            {
                "topic": name,
                "sample_reviews": int(group["review_id"].nunique()),
                "manual_positive": int(group["manual_topic_present"].sum()),
                "keyword_positive": int(group["keyword_match"].sum()),
                "accuracy": group["match"].mean(),
                "precision": tp / (tp + fp) if tp + fp else float("nan"),
                "recall": tp / (tp + fn) if tp + fn else float("nan"),
            }
        )
    pd.DataFrame(audit_summary).to_csv(
        OUTPUT_DIR / "manual_topic_audit_summary.csv", index=False
    )

    yearly = (
        df[df["year"].lt(2022)]
        .groupby("year")
        .agg(negative_reviews=("negative", "sum"), review_count=("review_id", "size"))
    )
    yearly["negative_share"] = yearly["negative_reviews"] / yearly["review_count"]
    for name in TOPIC_PATTERNS:
        yearly[f"{name}_mention_rate"] = (
            df[df["year"].lt(2022)]
            .groupby("year")[f"topic_{name}"]
            .mean()
        )
    yearly.reset_index().to_csv(OUTPUT_DIR / "yearly_trends.csv", index=False)

    theme_by_business = (
        df[df["negative"]]
        .groupby("business_id")[[f"topic_{name}" for name in TOPIC_PATTERNS]]
        .sum()
    )
    theme_by_business.columns = list(TOPIC_PATTERNS)
    business = business.merge(theme_by_business, on="business_id", how="left")
    business[list(TOPIC_PATTERNS)] = business[list(TOPIC_PATTERNS)].fillna(0)

    priority = business.nlargest(10, "risk_score").copy()
    priority["priority_rank"] = range(1, len(priority) + 1)
    priority["primary_theme"] = priority[list(TOPIC_PATTERNS)].idxmax(axis=1)
    priority["suggested_action"] = priority["primary_theme"].map(
        {
            "Layanan/staf": "Tinjau proses layanan dan coaching staf; verifikasi konteks ulasan.",
            "Waktu tunggu": "Periksa alur antrean dan waktu pemenuhan; verifikasi konteks ulasan.",
            "Harga/tagihan": "Audit transparansi harga/tagihan; verifikasi konteks ulasan.",
            "Kualitas produk": "Audit konsistensi produk; verifikasi konteks ulasan.",
            "Kebersihan": "Lakukan pemeriksaan kebersihan; verifikasi konteks ulasan.",
        }
    )
    priority_fields = [
        "priority_rank",
        "business_id",
        "risk_score",
        "negative_count",
        "negative_share",
        "interaction_mean",
        "latest_review",
        "primary_theme",
        "suggested_action",
    ]
    priority[priority_fields].to_csv(OUTPUT_DIR / "top_10_business_priority.csv", index=False)
    business.sort_values("risk_score", ascending=False).to_csv(
        OUTPUT_DIR / "business_risk_all.csv", index=False
    )

    response_candidates = df.sort_values(
        ["stars", "total_interaction", "date"],
        ascending=[True, False, False],
    ).head(100)
    response_candidates[
        ["review_id", "business_id", "date", "stars", "total_interaction", "text"]
    ].to_csv(OUTPUT_DIR / "review_response_candidates_top100.csv", index=False)

    quality = pd.DataFrame(
        [
            ("reviews", len(df)),
            ("businesses", df["business_id"].nunique()),
            ("users", df["user_id"].nunique()),
            ("missing_cells", int(df.isna().sum().sum())),
            ("duplicate_review_ids", int(df["review_id"].duplicated().sum())),
            ("repeated_text_values", int((df["text"].value_counts() > 1).sum())),
            (
                "extra_occurrences_of_repeated_text",
                int(df["text"].duplicated().sum()),
            ),
            ("reviews_per_business_min", int(df.groupby("business_id").size().min())),
            ("reviews_per_business_max", int(df.groupby("business_id").size().max())),
            ("date_min", df["date"].min()),
            ("date_max", df["date"].max()),
            ("interaction_min", int(df["total_interaction"].min())),
            ("interaction_max", int(df["total_interaction"].max())),
            ("negative_review_share", negative_share),
            ("one_star_share", one_star_share),
            ("top_10_percent_interaction_share", concentration),
            ("businesses_at_least_4_negative", int((business["negative_count"] >= 4).sum())),
            ("businesses_all_5_negative", int((business["negative_count"] == 5).sum())),
            ("reviews_in_2022_january_only", int(df["year"].eq(2022).sum())),
        ],
        columns=["metric", "value"],
    )
    quality.to_csv(OUTPUT_DIR / "data_quality_and_key_metrics.csv", index=False)

    make_dashboard(df, themes, yearly, business, priority, negative_share, concentration)
    write_memo(
        OUTPUT_DIR / "memo_rekomendasi_awal.md",
        df,
        themes,
        priority,
        negative_share,
        one_star_share,
        concentration,
        stability_rows,
        audit_summary,
    )
    print(f"Generated preliminary analysis outputs in: {OUTPUT_DIR}")
    print(themes.to_string(index=False))
    print(priority[priority_fields].to_string(index=False))


def make_dashboard(df, themes, yearly, business, priority, negative_share, concentration):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig = plt.figure(figsize=(16, 11), facecolor="#f6f7f9")
    grid = fig.add_gridspec(4, 2, height_ratios=[0.45, 0.62, 1.55, 1.65], hspace=0.45, wspace=0.25)
    title = fig.add_subplot(grid[0, :])
    title.axis("off")
    title.text(
        0,
        0.8,
        "Review teratas sering menyebut layanan/staf—bukan gambaran seluruh pelanggan",
        fontsize=17,
        weight="bold",
        color="#18212b",
    )
    title.text(
        0,
        0.25,
        "Dataset terbatas: 5 review teratas/bisnis | 2005–Jan 2022 | indikator eksploratif",
        fontsize=10,
        color="#59636e",
    )

    cards = fig.add_subplot(grid[1, :])
    cards.axis("off")
    risk_businesses = int((business["negative_count"] >= 4).sum())
    cards.text(
        0.02, 0.55, f"{negative_share:.1%}\nreview bintang 1–2",
        fontsize=16, weight="bold", color="#b5473c", va="center",
    )
    cards.text(
        0.36, 0.55, f"{risk_businesses:,}\nbisnis dengan ≥4/5 review negatif",
        fontsize=16, weight="bold", color="#b5473c", va="center",
    )
    cards.text(
        0.74, 0.55, f"{themes.iloc[0]['topic']}\ntopik paling disebut di review negatif",
        fontsize=12, weight="bold", color="#244c66", va="center",
    )

    ax_topics = fig.add_subplot(grid[2, 0])
    topic_plot = themes.sort_values("negative_mention_rate")
    y = list(range(len(topic_plot)))
    ax_topics.barh(
        [v - 0.18 for v in y],
        topic_plot["negative_mention_rate"] * 100,
        height=0.34,
        color="#b5473c",
        label="Negatif (1–2)",
    )
    ax_topics.barh(
        [v + 0.18 for v in y],
        topic_plot["positive_mention_rate"] * 100,
        height=0.34,
        color="#9aa6b2",
        label="Positif (4–5)",
    )
    ax_topics.set_yticks(y, topic_plot["topic"])
    ax_topics.set_title("Penyebutan topik: review negatif vs positif")
    ax_topics.set_xlabel("% review dalam kelompok yang menyebut topik")
    ax_topics.legend(frameon=False, fontsize=8)
    ax_topics.grid(axis="x", alpha=0.2)

    ax_trend = fig.add_subplot(grid[2, 1])
    for name in TOPIC_PATTERNS:
        ax_trend.plot(
            yearly.index,
            yearly[f"{name}_mention_rate"] * 100,
            marker="o",
            markersize=2,
            linewidth=1.5,
            label=name,
        )
    ax_trend.set_title("Penyebutan topik per tahun (review teratas)")
    ax_trend.set_ylabel("% dari review pada tahun itu")
    ax_trend.set_xlabel("Tahun (2022 dikecualikan: hanya Januari)")
    ax_trend.legend(frameon=False, fontsize=7, ncol=2)
    ax_trend.grid(alpha=0.2)

    ax_scatter = fig.add_subplot(grid[3, 0])
    median_neg = business["negative_share"].median()
    median_interaction = business["interaction_mean"].median()
    ax_scatter.axvline(median_neg, color="#89939e", linestyle="--", linewidth=1)
    ax_scatter.axhline(median_interaction, color="#89939e", linestyle="--", linewidth=1)
    points = ax_scatter.scatter(
        business["negative_share"],
        business["interaction_mean"],
        c=business["risk_score"],
        cmap="OrRd",
        s=18,
        alpha=0.55,
        edgecolors="none",
    )
    ax_scatter.set_title("Prioritas bisnis: porsi negatif vs interaksi rata-rata")
    ax_scatter.set_xlabel("Porsi review bintang 1–2")
    ax_scatter.set_ylabel("Rata-rata total_interaction")
    ax_scatter.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0%}"))
    fig.colorbar(points, ax=ax_scatter, label="Skor risiko eksploratif")
    ax_scatter.text(
        0.02,
        -0.23,
        f"10% review teratas menyumbang {concentration:.1%} interaksi; titik tidak mewakili seluruh review.",
        transform=ax_scatter.transAxes,
        fontsize=8,
        color="#59636e",
    )

    ax_table = fig.add_subplot(grid[3, 1])
    ax_table.axis("off")
    ax_table.set_title("10 kandidat prioritas (ID anonim; perlu verifikasi manual)", loc="left")
    table_rows = [
        [
            str(int(row.priority_rank)),
            row.business_id[:12] + "…",
            f"{row.negative_share:.0%}",
            row.primary_theme,
        ]
        for row in priority.itertuples()
    ]
    table = ax_table.table(
        cellText=table_rows,
        colLabels=["#", "Business ID", "Negatif", "Topik*"],
        colLoc="left",
        cellLoc="left",
        loc="upper left",
        colWidths=[0.06, 0.34, 0.16, 0.34],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.scale(1, 1.15)
    ax_table.text(
        0,
        -0.1,
        "*Topik berasal dari pencocokan kata kunci, bukan label keluhan tervalidasi.",
        transform=ax_table.transAxes,
        fontsize=8,
        color="#59636e",
    )
    fig.savefig(OUTPUT_DIR / "dashboard_awal.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def write_memo(
    path,
    df,
    themes,
    priority,
    negative_share,
    one_star_share,
    concentration,
    stability,
    audit_summary,
):
    highest = themes.iloc[0]
    neg_median = df.loc[df["stars"].eq(1), "total_interaction"].median()
    mid_median = df.loc[df["stars"].isin([3, 4]), "total_interaction"].median()
    rows = "\n".join(
        f"| {int(r.priority_rank)} | `{r.business_id}` | {r.negative_share:.0%} | "
        f"{r.primary_theme} | {r.suggested_action} |"
        for r in priority.itertuples()
    )
    stability_text = "\n".join(
        f"- `{r['scenario']}`: rank correlation {r['spearman_rank_correlation']:.3f}; "
        f"top-10 overlap {r['top_10_overlap_with_baseline']}/10."
        for r in stability
    )
    themes_table = "\n".join(
        f"| {r.topic} | {r.negative_mention_rate:.1%} | {r.positive_mention_rate:.1%} |"
        for r in themes.itertuples()
    )
    audit_table = "\n".join(
        f"| {r['topic']} | {r['manual_positive']} | {r['keyword_positive']} | "
        f"{r['precision']:.1%} | {r['recall']:.1%} | {r['accuracy']:.1%} |"
        for r in audit_summary
    )
    content = f"""# Memo rekomendasi awal: review bisnis

## Kesimpulan untuk keputusan

Dalam file yang tersedia, **{negative_share:.1%}** review teratas memiliki rating 1–2 dan **{one_star_share:.1%}** memiliki 1 bintang. Ini bukan tingkat ketidakpuasan pelanggan: dataset memuat tepat 5 review per bisnis dan bukan seluruh review. Hasil hanya mendukung triase eksploratif terhadap rekam jejak review yang tersedia.

Topik yang paling sering terdeteksi pada review negatif adalah **{highest.topic}** ({highest.negative_mention_rate:.1%} review negatif menyebut kata kunci topik tersebut). Pencocokan kata kunci mendeteksi penyebutan, bukan apakah konteksnya keluhan; audit 16 ulasan masih terlalu kecil untuk menetapkan prioritas program.

## Temuan dan tindak lanjut

| Topik | Disebut pada negatif (1–2 bintang) | Disebut pada positif (4–5 bintang) |
|---|---:|---:|
{themes_table}

Audit manual pilot atas 16 review (8 rating 1–2 dan 8 rating 4–5) memeriksa apakah topik benar-benar disebut, bukan apakah itu keluhan. Hasil berikut mengukur kesesuaian rule kata kunci dengan label manual pada sampel kecil ini saja; bukan estimasi akurasi model untuk seluruh korpus.

| Topik | Label manual positif | Keyword positif | Precision | Recall | Agreement |
|---|---:|---:|---:|---:|---:|
{audit_table}

10% review dengan interaksi tertinggi menyumbang {concentration:.1%} dari seluruh `total_interaction`. Median interaksi review bintang 1 adalah {neg_median:g}, dibanding {mid_median:g} untuk bintang 3–4. Popularitas/interaksi tidak sama dengan tingkat keparahan.

## Kandidat prioritas (bukan keputusan operasional)

Skor eksploratif = 50% porsi review bintang 1–2 + 25% persentil rata-rata interaksi bisnis + 25% kebaruan tanggal review relatif pada periode dataset (2005–Jan 2022). ID bisnis anonim karena nama/lokasi tidak tersedia. Tindakannya merupakan hipotesis untuk ditinjau, bukan kesimpulan atas bisnis tertentu.

| # | Business ID | Porsi negatif | Topik indikatif | Langkah validasi/tindakan awal |
|---:|---|---:|---|---|
{rows}

Uji bobot alternatif:
{stability_text}

## Rekomendasi

1. Minta seluruh review, metadata bisnis, riwayat respons, dan konfirmasi definisi `total_interaction` serta aturan pemilihan data.
2. Perluas audit manual pada sampel lebih besar dan tinjau konteks kata kunci; jangan menyebut hasil rule ini sebagai akurasi model.
3. Setelah data lengkap, validasi tren, skor risiko, daftar 10 bisnis, dan aturan respons dengan pemilik bisnis.
4. Tetapkan pemilik tindakan dan KPI hanya setelah konteks kategori/lokasi dan proses operasional diketahui.

**Batasan:** periode berhenti 19 Januari 2022; angka 2022 hanya Januari. Tidak tersedia nama/kategori/lokasi, seluruh review, penjualan/transaksi/churn, atau riwayat respons. Karena itu dashboard ini historis dan tidak dapat digunakan untuk menyimpulkan ROI, sebab-akibat, atau review yang masih perlu direspons sekarang.
"""
    path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
