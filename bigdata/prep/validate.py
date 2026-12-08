#!/usr/bin/env python3
import subprocess
import sys
import time
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq
import pyarrow.compute as pc


def format_size(num_bytes: int) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if num_bytes < 1024.0:
            return f"{num_bytes:.2f} {unit}"
        num_bytes /= 1024.0
    return f"{num_bytes:.2f} TB"


def main():
    t0 = time.time()
    project_root = Path(__file__).resolve().parents[2]
    raw_dir = project_root / "bigdata" / "data" / "raw" / "ml-25m"
    processed_dir = project_root / "bigdata" / "data" / "processed"

    ratings_csv = raw_dir / "ratings.csv"
    ratings_pq = processed_dir / "ratings.parquet"
    movies_pq = processed_dir / "movies.parquet"
    stats_pq = processed_dir / "movie_stats.parquet"
    catalog_csv = processed_dir / "catalog.csv"

    all_passed = True

    def report(check_name: str, passed: bool, detail: str):
        nonlocal all_passed
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_passed = False
        print(f"[{status}] {check_name}: {detail}")

    # 1. Row count of ratings.parquet == wc -l ratings.csv - 1 == 25,000,095
    wc_out = subprocess.check_output(["wc", "-l", str(ratings_csv)], text=True).strip()
    csv_total_lines = int(wc_out.split()[0])
    csv_data_rows = csv_total_lines - 1

    pf_ratings = pq.ParquetFile(ratings_pq)
    pq_rows = pf_ratings.metadata.num_rows
    expected_rows = 25_000_095
    c1_pass = (pq_rows == csv_data_rows) and (pq_rows == expected_rows)
    report(
        "Ratings row count",
        c1_pass,
        f"ratings.parquet={pq_rows:,}, ratings.csv(wc -l - 1)={csv_data_rows:,}, expected={expected_rows:,}",
    )

    # 2 & 3 & 4. Check nulls in userId/movieId/rating, rating range 0.5..5.0, and movieIds in movies.parquet
    null_user = 0
    null_movie = 0
    null_rating = 0
    min_rating = float("inf")
    max_rating = float("-inf")
    rating_movie_ids = set()

    for batch in pf_ratings.iter_batches(batch_size=2_000_000, columns=["userId", "movieId", "rating"]):
        null_user += batch.column("userId").null_count
        null_movie += batch.column("movieId").null_count
        null_rating += batch.column("rating").null_count

        r_col = batch.column("rating")
        b_min = pc.min(r_col).as_py()
        b_max = pc.max(r_col).as_py()
        if b_min is not None and b_min < min_rating:
            min_rating = b_min
        if b_max is not None and b_max > max_rating:
            max_rating = b_max

        unique_mids = pc.unique(batch.column("movieId")).to_pylist()
        rating_movie_ids.update(unique_mids)

    c2_pass = (null_user == 0) and (null_movie == 0) and (null_rating == 0)
    report(
        "No nulls in userId/movieId/rating",
        c2_pass,
        f"null_userId={null_user}, null_movieId={null_movie}, null_rating={null_rating}",
    )

    c3_pass = (min_rating >= 0.5) and (max_rating <= 5.0)
    report(
        "Rating range in [0.5, 5.0]",
        c3_pass,
        f"min_rating={min_rating}, max_rating={max_rating}",
    )

    movies_df = pq.read_table(movies_pq, columns=["movieId", "genres"]).to_pandas()
    movies_id_set = set(movies_df["movieId"].tolist())
    missing_mids = rating_movie_ids - movies_id_set
    c4_pass = len(missing_mids) == 0
    report(
        "All rating movieIds exist in movies.parquet",
        c4_pass,
        f"distinct_rating_movies={len(rating_movie_ids):,}, movies_parquet={len(movies_id_set):,}, missing={len(missing_mids)}",
    )

    # 5. catalog.csv: 5000 rows, no duplicate movieId, has Horror movies (count and print)
    cat_df = pd.read_csv(catalog_csv)
    cat_rows = len(cat_df)
    cat_unique_mids = cat_df["movieId"].nunique()
    horror_mask = cat_df["genres_str"].fillna("").str.split("|").apply(lambda g: "Horror" in g)
    horror_count = int(horror_mask.sum())
    c5_pass = (cat_rows == 5000) and (cat_unique_mids == 5000) and (horror_count > 0)
    report(
        "catalog.csv validation",
        c5_pass,
        f"rows={cat_rows}, unique_movieId={cat_unique_mids}, Horror_movies_count={horror_count}",
    )

    # 6. Output file sizes
    out_files = [ratings_pq, movies_pq, stats_pq, catalog_csv]
    sizes_ok = all(f.exists() and f.stat().st_size > 0 for f in out_files)
    size_details = ", ".join(
        f"{f.name}={f.stat().st_size:,} B ({format_size(f.stat().st_size)})"
        for f in out_files
        if f.exists()
    )
    report("Output files exist & non-empty", sizes_ok, size_details)

    print("\n### Bảng kích thước file đầu ra (script-generated)")
    print("| File | Bytes | Human Readable | Rows |")
    print("|---|---:|---:|---:|")
    row_counts = {
        "ratings.parquet": pq_rows,
        "movies.parquet": len(movies_df),
        "movie_stats.parquet": pq.ParquetFile(stats_pq).metadata.num_rows,
        "catalog.csv": cat_rows,
    }
    for f in out_files:
        sz = f.stat().st_size
        print(f"| `{f.name}` | {sz:,} | {format_size(sz)} | {row_counts[f.name]:,} |")

    print("\n### Bảng Top 10 Genre theo số phim trong `movies.parquet` (script-generated)")
    print("| Hạng | Genre | Số lượng phim (`movies.parquet`) | Số lượng phim (`catalog.csv`) |")
    print("|---:|---|---:|---:|")
    genre_counts_all = movies_df["genres"].explode().dropna().value_counts().head(10)
    cat_genres_counts = (
        cat_df["genres_str"].dropna().str.split("|").explode().value_counts()
    )
    for rank, (genre, count) in enumerate(genre_counts_all.items(), start=1):
        cat_cnt = int(cat_genres_counts.get(genre, 0))
        print(f"| {rank} | {genre} | {int(count):,} | {cat_cnt:,} |")

    print(f"\nValidate elapsed time: {time.time() - t0:.2f}s")

    if not all_passed:
        sys.exit(1)


if __name__ == "__main__":
    main()
