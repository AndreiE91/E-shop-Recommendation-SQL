import re
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# -----------------------------
# CONFIG
# -----------------------------
INPUT_FILE = "sql_benchmark_results.txt"
OUTPUT_CSV = "sql_benchmark_summary.csv"
OUTPUT_DIR = "plots"

Path(OUTPUT_DIR).mkdir(exist_ok=True)

# -----------------------------
# REGEX PATTERNS
# -----------------------------
section_pattern = re.compile(
    r"(LOCAL|AZURE)\s*-\s*(SMALL|MEDIUM|LARGE)\s*-\s*(COLD|HOT).*",
    re.IGNORECASE
)

query_pattern = re.compile(r"QUERY\s+(Q[1-5])", re.IGNORECASE)
exec_time_pattern = re.compile(r"Execution Time:\s*([0-9.]+)\s*ms", re.IGNORECASE)

# -----------------------------
# PARSING
# -----------------------------
rows = []

current_env = None
current_size = None
current_cache = None
current_query = None

with open(INPUT_FILE, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()

        # Detect section
        sec = section_pattern.search(line)
        if sec:
            current_env = sec.group(1).upper()
            current_size = sec.group(2).upper()
            current_cache = sec.group(3).upper()
            current_query = None
            continue

        # Detect query
        q = query_pattern.search(line)
        if q:
            current_query = q.group(1).upper()
            continue

        # Detect execution time
        t = exec_time_pattern.search(line)
        if t and all([current_env, current_size, current_cache, current_query]):
            rows.append({
                "env": current_env,
                "size": current_size,
                "cache": current_cache,
                "query": current_query,
                "execution_ms": float(t.group(1))
            })

# -----------------------------
# DATAFRAME
# -----------------------------
df = pd.DataFrame(rows)

# Save raw extracted data
df.to_csv("sql_benchmark_raw_extracted.csv", index=False)

# -----------------------------
# HOT AGGREGATION
# -----------------------------
hot_df = df[df["cache"] == "HOT"].groupby(
    ["env", "size", "query"]
)["execution_ms"].agg(["mean", "min", "max"]).reset_index()

hot_df.rename(columns={
    "mean": "hot_avg_ms",
    "min": "hot_min_ms",
    "max": "hot_max_ms"
}, inplace=True)

# -----------------------------
# COLD DATA
# -----------------------------
cold_df = df[df["cache"] == "COLD"].rename(columns={
    "execution_ms": "cold_ms"
})

# -----------------------------
# MERGE HOT + COLD
# -----------------------------
summary = pd.merge(
    cold_df,
    hot_df,
    on=["env", "size", "query"],
    how="left"
)

summary.to_csv(OUTPUT_CSV, index=False)
print(f"✅ Summary CSV written to {OUTPUT_CSV}")

# -----------------------------
# PLOTS
# -----------------------------
def plot_scalability(env):
    env_df = summary[summary["env"] == env]

    plt.figure()
    for q in ["Q1", "Q2", "Q3", "Q4", "Q5"]:
        q_df = env_df[env_df["query"] == q]
        sizes = ["SMALL", "MEDIUM", "LARGE"]
        y = [q_df[q_df["size"] == s]["hot_avg_ms"].values[0] for s in sizes if not q_df[q_df["size"] == s].empty]
        plt.plot(sizes[:len(y)], y, marker="o", label=q)

    plt.title(f"{env} SQL Scalability (HOT Avg)")
    plt.xlabel("Dataset Size")
    plt.ylabel("Execution Time (ms)")
    plt.legend()
    plt.grid(True)
    plt.savefig(Path(OUTPUT_DIR) / f"{env.lower()}_scalability.png")
    plt.close()


def plot_local_vs_azure(size):
    local = summary[(summary["env"] == "LOCAL") & (summary["size"] == size)]
    azure = summary[(summary["env"] == "AZURE") & (summary["size"] == size)]

    plt.figure()
    plt.plot(local["query"], local["hot_avg_ms"], marker="o", label="Local")
    plt.plot(azure["query"], azure["hot_avg_ms"], marker="o", label="Azure")

    plt.title(f"Local vs Azure SQL Performance ({size})")
    plt.xlabel("Query")
    plt.ylabel("Execution Time (ms)")
    plt.legend()
    plt.grid(True)
    plt.savefig(Path(OUTPUT_DIR) / f"local_vs_azure_{size.lower()}.png")
    plt.close()


def plot_cold_vs_hot(env, size):
    df_cs = summary[(summary["env"] == env) & (summary["size"] == size)]

    plt.figure()
    x = df_cs["query"]
    cold = df_cs["cold_ms"]
    hot = df_cs["hot_avg_ms"]

    plt.bar(x, cold, width=0.4, label="Cold", align="center")
    plt.bar(x, hot, width=0.4, label="Hot", align="edge")

    plt.title(f"Cold vs Hot SQL ({env} - {size})")
    plt.xlabel("Query")
    plt.ylabel("Execution Time (ms)")
    plt.legend()
    plt.grid(True)
    plt.savefig(Path(OUTPUT_DIR) / f"cold_vs_hot_{env.lower()}_{size.lower()}.png")
    plt.close()


# -----------------------------
# GENERATE ALL REQUIRED PLOTS
# -----------------------------
plot_scalability("LOCAL")
plot_scalability("AZURE")

for s in ["MEDIUM", "LARGE"]:
    plot_local_vs_azure(s)

for e in ["LOCAL", "AZURE"]:
    for s in ["SMALL", "MEDIUM", "LARGE"]:
        if not summary[(summary["env"] == e) & (summary["size"] == s)].empty:
            plot_cold_vs_hot(e, s)

print("✅ All plots generated in 'plots/' folder")
