#!/usr/bin/env python3
"""PDFの請求書を「会社名_日付.pdf」形式にリネームするスクリプト"""

import sys
import re
import os
from pathlib import Path
import fitz  # pymupdf


def extract_date(text):
    patterns = [
        r'(\d{4})[年/\-](\d{1,2})[月/\-](\d{1,2})日?',
        r'(\d{4})(\d{2})(\d{2})',
        r'令和(\d+)年(\d{1,2})月(\d{1,2})日',
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            if '令和' in pat:
                year = 2018 + int(m.group(1))
                month = m.group(2)
                day = m.group(3)
            else:
                year, month, day = m.group(1), m.group(2), m.group(3)
            return f"{year}{int(month):02d}{int(day):02d}"
    return None


def extract_company(text):
    patterns = [
        r'(株式会社\s*[\w\s぀-鿿]+?)(?:[\s　]|$|\n|御中|様)',
        r'(有限会社\s*[\w\s぀-鿿]+?)(?:[\s　]|$|\n|御中|様)',
        r'(合同会社\s*[\w\s぀-鿿]+?)(?:[\s　]|$|\n|御中|様)',
        r'([\w぀-鿿]+(?:株式会社|有限会社|合同会社))',
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            name = m.group(1).strip().replace('\n', '').replace('　', '').replace(' ', '')
            if len(name) > 2:
                return name
    return None


def safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', '_', name)


def rename_pdfs(directory):
    directory = Path(directory)
    if not directory.exists():
        print(f"エラー: ディレクトリが見つかりません: {directory}")
        sys.exit(1)

    pdf_files = list(directory.glob("*.pdf"))
    if not pdf_files:
        print("PDFファイルが見つかりませんでした。")
        return

    print(f"{len(pdf_files)} 件のPDFを処理します...\n")

    for pdf_path in sorted(pdf_files):
        try:
            doc = fitz.open(str(pdf_path))
            text = ""
            for page in doc:
                text += page.get_text()
            doc.close()

            date = extract_date(text)
            company = extract_company(text)

            if not date:
                date = "日付不明"
            if not company:
                company = "会社名不明"

            new_name = safe_filename(f"{company}_{date}.pdf")
            new_path = pdf_path.parent / new_name

            # 同名ファイルが存在する場合は連番を付ける
            counter = 1
            while new_path.exists() and new_path != pdf_path:
                stem = f"{company}_{date}_{counter}"
                new_name = safe_filename(f"{stem}.pdf")
                new_path = pdf_path.parent / new_name
                counter += 1

            if new_path == pdf_path:
                print(f"スキップ (変更なし): {pdf_path.name}")
            else:
                pdf_path.rename(new_path)
                print(f"  {pdf_path.name}")
                print(f"→ {new_name}\n")

        except Exception as e:
            print(f"エラー ({pdf_path.name}): {e}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("使い方: python3 rename_invoices.py <PDFフォルダのパス>")
        sys.exit(1)

    rename_pdfs(sys.argv[1])
    print("完了しました。")
