#!/usr/bin/env python3
"""
請求書PDFを「日付_発行者_金額.pdf」形式に自動リネームするスクリプト

使い方:
  python rename_invoices.py <フォルダのパス>

例:
  python rename_invoices.py ~/Desktop/外注費
"""

import sys
import os
import re
import fitz  # PyMuPDF
from pathlib import Path


def extract_date(text):
    # 2026/04/30 形式
    m = re.search(r'(\d{4})[/年](\d{1,2})[/月](\d{1,2})', text)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return None


def extract_amount(text):
    # 「合計」や「ご請求金額」の後の金額を探す
    patterns = [
        r'ご請求金額[^\d]*¥?\s*([\d,]+)',
        r'合計\s*¥?\s*([\d,]+)',
    ]
    for pattern in patterns:
        matches = re.findall(pattern, text)
        if matches:
            # 一番大きい金額を採用（合計行のもの）
            amounts = [int(m.replace(',', '')) for m in matches]
            return max(amounts)
    return None


def extract_issuer(text):
    # 「御中」の前の行が宛先なのでスキップ、発行者は請求書の右上や下部にある
    # 「株式会社XX」「合同会社XX」「個人名」を探す
    # まず会社名
    m = re.search(r'(株式会社|合同会社|有限会社)([^\s\n　]{1,20})', text)
    if m:
        # 「合同会社TRD」は宛先なのでスキップ
        company = m.group(1) + m.group(2)
        if 'TRD' not in company:
            return company
    # 次の会社名候補を探す
    for m in re.finditer(r'(株式会社|合同会社|有限会社)([^\s\n　]{1,20})', text):
        company = m.group(1) + m.group(2)
        if 'TRD' not in company:
            return company
    # 個人名（請求番号の近くにある名前を探す）
    # 「請求番号: XXXXXX\n名前」パターン
    m = re.search(r'請求番号[^\n]*\n([^\n]{2,20})\n', text)
    if m:
        name = m.group(1).strip()
        if name and not re.search(r'[0-9\-/]', name):
            return name
    return None


def sanitize(name):
    # ファイル名に使えない文字を除去
    return re.sub(r'[\\/:*?"<>|]', '', name)


def rename_pdfs(folder_path):
    folder = Path(folder_path).expanduser()
    if not folder.exists():
        print(f"エラー: フォルダが見つかりません: {folder}")
        sys.exit(1)

    pdf_files = list(folder.glob("*.pdf"))
    if not pdf_files:
        print("PDFファイルが見つかりませんでした。")
        return

    print(f"{len(pdf_files)} 件のPDFを処理します...\n")

    for pdf_path in sorted(pdf_files):
        try:
            with fitz.open(str(pdf_path)) as pdf:
                text = "\n".join(page.get_text() for page in pdf)

            date = extract_date(text)
            amount = extract_amount(text)
            issuer = extract_issuer(text)

            if not all([date, amount, issuer]):
                print(f"[スキップ] {pdf_path.name}")
                print(f"  → 取得できた情報: 日付={date}, 発行者={issuer}, 金額={amount}")
                continue

            new_name = sanitize(f"{date}_{issuer}_{amount}円.pdf")
            new_path = pdf_path.parent / new_name

            # 同名ファイルが既にある場合はスキップ
            if new_path.exists() and new_path != pdf_path:
                print(f"[スキップ] {pdf_path.name} → 同名ファイルが既に存在します")
                continue

            pdf_path.rename(new_path)
            print(f"[完了] {pdf_path.name}")
            print(f"    → {new_name}")

        except Exception as e:
            print(f"[エラー] {pdf_path.name}: {e}")

    print("\n処理完了！")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    rename_pdfs(sys.argv[1])
