"""
日本株 移動平均線スクリーナー
スイングトレード向け銘柄絞り込みツール
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import sys

# ========== 設定 ==========

# スクリーニング条件（必要に応じてここを変更）
MA_SHORT = 5     # 短期MA（日）
MA_MID   = 25    # 中期MA（日）
MA_LONG  = 75    # 長期MA（日）

# 出来高急増の判定倍率
VOLUME_SURGE_RATIO = 2.0  # 直近出来高が20日平均の何倍以上か

# データ取得期間（長めにとってMA計算を安定させる）
FETCH_DAYS = 120

# ========== 対象銘柄リスト（日経225 + 東証主要銘柄） ==========
# 「コード.T」形式。必要に応じて追加・変更してください。

TICKERS = [
    "7203.T",  # トヨタ自動車
    "6758.T",  # ソニーグループ
    "6861.T",  # キーエンス
    "8306.T",  # 三菱UFJ
    "9984.T",  # ソフトバンクG
    "6954.T",  # ファナック
    "4063.T",  # 信越化学
    "9432.T",  # NTT
    "8035.T",  # 東京エレクトロン
    "4519.T",  # 中外製薬
    "6367.T",  # ダイキン工業
    "7267.T",  # ホンダ
    "6501.T",  # 日立製作所
    "4568.T",  # 第一三共
    "8316.T",  # 三井住友FG
    "7741.T",  # HOYA
    "6902.T",  # デンソー
    "2413.T",  # エムスリー
    "4661.T",  # オリエンタルランド
    "6098.T",  # リクルートHD
    "9433.T",  # KDDI
    "7974.T",  # 任天堂
    "4543.T",  # テルモ
    "8058.T",  # 三菱商事
    "6273.T",  # SMC
    "3659.T",  # ネクソン
    "4901.T",  # 富士フイルム
    "2802.T",  # 味の素
    "8591.T",  # オリックス
    "9201.T",  # 日本航空
    "9202.T",  # ANA
    "3382.T",  # セブン&アイ
    "8267.T",  # イオン
    "7751.T",  # キヤノン
    "6645.T",  # オムロン
    "4452.T",  # 花王
    "2914.T",  # JT
    "5108.T",  # ブリヂストン
    "6762.T",  # TDK
    "4503.T",  # アステラス製薬
]

# ========== スクリーニング関数 ==========

def fetch_data(ticker: str, days: int) -> pd.DataFrame | None:
    end = datetime.today()
    start = end - timedelta(days=days)
    try:
        df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
        if df.empty or len(df) < MA_LONG:
            return None
        return df
    except Exception:
        return None


def calc_mas(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    close = df["Close"]
    df["MA_SHORT"] = close.rolling(MA_SHORT).mean()
    df["MA_MID"]   = close.rolling(MA_MID).mean()
    df["MA_LONG"]  = close.rolling(MA_LONG).mean()
    df["VOL_MA20"] = df["Volume"].rolling(20).mean()
    return df


def check_golden_cross(df: pd.DataFrame) -> bool:
    """直近でMA_SHORT がMA_MID を上抜けたか（ゴールデンクロス）"""
    if len(df) < 2:
        return False
    prev = df.iloc[-2]
    curr = df.iloc[-1]
    return (prev["MA_SHORT"] <= prev["MA_MID"]) and (curr["MA_SHORT"] > curr["MA_MID"])


def check_trend_alignment(df: pd.DataFrame) -> bool:
    """株価 > MA_SHORT > MA_MID > MA_LONG の順列アライメント（上昇トレンド）"""
    row = df.iloc[-1]
    close = float(row["Close"].iloc[0]) if hasattr(row["Close"], "iloc") else float(row["Close"])
    return (
        close > float(row["MA_SHORT"])
        and float(row["MA_SHORT"]) > float(row["MA_MID"])
        and float(row["MA_MID"]) > float(row["MA_LONG"])
    )


def check_ma_cross_conditions(df: pd.DataFrame) -> dict:
    """各MAクロス条件を判定して辞書で返す"""
    row = df.iloc[-1]

    def v(col):
        val = row[col]
        return float(val.iloc[0]) if hasattr(val, "iloc") else float(val)

    close    = v("Close")
    ma_s     = v("MA_SHORT")
    ma_m     = v("MA_MID")
    ma_l     = v("MA_LONG")
    vol      = v("Volume")
    vol_ma20 = v("VOL_MA20")

    golden_cross   = check_golden_cross(df)
    trend_align    = check_trend_alignment(df)
    above_mid_ma   = close > ma_m
    above_long_ma  = close > ma_l
    mid_above_long = ma_m > ma_l
    vol_surge      = (vol / vol_ma20 >= VOLUME_SURGE_RATIO) if vol_ma20 > 0 else False

    return {
        "close":         close,
        "ma_short":      ma_s,
        "ma_mid":        ma_m,
        "ma_long":       ma_l,
        "golden_cross":  golden_cross,
        "trend_align":   trend_align,
        "above_mid_ma":  above_mid_ma,
        "above_long_ma": above_long_ma,
        "mid_above_long":mid_above_long,
        "vol_surge":     vol_surge,
    }


def screen_ticker(ticker: str) -> dict | None:
    df = fetch_data(ticker, FETCH_DAYS)
    if df is None:
        return None
    df = calc_mas(df)
    df.dropna(inplace=True)
    if df.empty:
        return None
    cond = check_ma_cross_conditions(df)
    cond["ticker"] = ticker
    return cond


# ========== 表示 ==========

CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
RESET  = "\033[0m"
BOLD   = "\033[1m"


def flag(val: bool) -> str:
    return f"{GREEN}✓{RESET}" if val else f"{RED}✗{RESET}"


def print_header():
    print(f"\n{BOLD}{'='*70}{RESET}")
    print(f"{BOLD}  日本株 移動平均線スクリーナー  {datetime.today().strftime('%Y-%m-%d %H:%M')}{RESET}")
    print(f"  MA設定: 短期{MA_SHORT}日 / 中期{MA_MID}日 / 長期{MA_LONG}日")
    print(f"  出来高急増判定: 20日平均の{VOLUME_SURGE_RATIO}倍以上")
    print(f"{'='*70}{RESET}\n")


def print_result(r: dict):
    ticker = r["ticker"]
    close  = r["close"]

    score = sum([
        r["golden_cross"],
        r["trend_align"],
        r["above_long_ma"],
        r["mid_above_long"],
        r["vol_surge"],
    ])

    color = GREEN if score >= 4 else YELLOW if score >= 2 else RESET

    print(f"{color}{BOLD}{ticker}{RESET}  現在値: {close:>8.0f}円  スコア: {score}/5")
    print(f"  MA{MA_SHORT}:{r['ma_short']:>8.0f}  MA{MA_MID}:{r['ma_mid']:>8.0f}  MA{MA_LONG}:{r['ma_long']:>8.0f}")
    print(
        f"  {flag(r['golden_cross'])}ゴールデンクロス  "
        f"{flag(r['trend_align'])}トレンドアライメント  "
        f"{flag(r['above_long_ma'])}長期MA上  "
        f"{flag(r['vol_surge'])}出来高急増"
    )
    print()


# ========== メイン ==========

def main():
    print_header()
    print(f"対象銘柄数: {len(TICKERS)} 件 — データ取得中...\n")

    results = []
    for i, ticker in enumerate(TICKERS, 1):
        sys.stdout.write(f"\r  進捗: {i}/{len(TICKERS)}  ({ticker})        ")
        sys.stdout.flush()
        r = screen_ticker(ticker)
        if r:
            results.append(r)

    print(f"\r  完了: {len(results)} 件取得                          \n")

    if not results:
        print("データを取得できた銘柄がありません。")
        return

    # スコア順にソート
    results.sort(key=lambda x: (
        x["golden_cross"] * 2 +
        x["trend_align"] * 2 +
        x["above_long_ma"] +
        x["mid_above_long"] +
        x["vol_surge"]
    ), reverse=True)

    # ゴールデンクロス銘柄
    gc = [r for r in results if r["golden_cross"]]
    print(f"{BOLD}{CYAN}■ ゴールデンクロス銘柄 ({len(gc)}件){RESET}")
    print("-" * 70)
    if gc:
        for r in gc:
            print_result(r)
    else:
        print("  該当なし\n")

    # トレンドアライメント銘柄（GC除く）
    ta = [r for r in results if r["trend_align"] and not r["golden_cross"]]
    print(f"{BOLD}{CYAN}■ トレンドアライメント銘柄 ({len(ta)}件){RESET}")
    print("-" * 70)
    if ta:
        for r in ta:
            print_result(r)
    else:
        print("  該当なし\n")

    # 長期MA上・中期MA上昇中（それ以外）
    other = [r for r in results if not r["golden_cross"] and not r["trend_align"] and r["above_long_ma"] and r["mid_above_long"]]
    print(f"{BOLD}{CYAN}■ 長期MA上・中期MA上昇中 ({len(other)}件){RESET}")
    print("-" * 70)
    if other:
        for r in other:
            print_result(r)
    else:
        print("  該当なし\n")

    print(f"{BOLD}{'='*70}{RESET}")
    print(f"  総スキャン: {len(TICKERS)}銘柄  /  ヒット合計: {len(gc)+len(ta)+len(other)}銘柄")
    print(f"{BOLD}{'='*70}{RESET}\n")


if __name__ == "__main__":
    main()
