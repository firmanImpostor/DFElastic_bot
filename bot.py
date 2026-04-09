import logging
import os
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple
import zipfile

import rarfile
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters


logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

ATM_KEYWORD = 'ATM ID :'
ELASTIC_KEYWORDS = [
    '4387700',
    'Present ERROR, forced to OK',
]
TEXT_EXTENSIONS = {'.txt', '.jrn', '.file'}


def get_allowed_group_ids() -> set[int]:
    raw = os.getenv("ALLOWED_GROUP_IDS", "").strip()
    if not raw:
        return set()
    result: set[int] = set()
    for part in raw.split(","):
        value = part.strip()
        if not value:
            continue
        try:
            result.add(int(value))
        except ValueError:
            logger.warning("Invalid group id in ALLOWED_GROUP_IDS: %s", value)
    return result


def is_group_chat(update: Update) -> bool:
    chat = update.effective_chat
    if chat is None:
        return False
    return chat.type in {"group", "supergroup"}


def is_allowed_group(update: Update) -> bool:
    chat = update.effective_chat
    if chat is None:
        return False
    allowed_ids = get_allowed_group_ids()
    if not allowed_ids:
        return True
    return chat.id in allowed_ids


def decode_text(raw: bytes) -> str:
    for enc in ('utf-8', 'utf-16', 'latin-1'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode('utf-8', errors='replace')


def find_lines_from_text(
    text: str, source_name: str
) -> Tuple[List[str], List[str], Dict[str, int]]:
    atm_id_lines: List[str] = []
    elastic_lines: List[str] = []
    counts: Dict[str, int] = {key: 0 for key in ELASTIC_KEYWORDS}
    lowered_elastic_keywords = [k.lower() for k in ELASTIC_KEYWORDS]

    for line in text.splitlines():
        clean_line = line.strip()
        if not clean_line:
            continue

        line_lower = clean_line.lower()
        if ATM_KEYWORD.lower() in line_lower:
            atm_id_lines.append(f'[{source_name}] {clean_line}')

        if any(k in line_lower for k in lowered_elastic_keywords):
            elastic_lines.append(f'[{source_name}] {clean_line}')
            for idx, keyword_lower in enumerate(lowered_elastic_keywords):
                if keyword_lower in line_lower:
                    counts[ELASTIC_KEYWORDS[idx]] += 1

    return atm_id_lines, elastic_lines, counts


def process_text_file(path: Path) -> Tuple[List[str], List[str], Dict[str, int]]:
    raw = path.read_bytes()
    text = decode_text(raw)
    return find_lines_from_text(text, path.name)


def process_zip(path: Path) -> Tuple[List[str], List[str], Dict[str, int], List[str]]:
    atm_id_lines: List[str] = []
    elastic_lines: List[str] = []
    counts: Dict[str, int] = {key: 0 for key in ELASTIC_KEYWORDS}
    skipped: List[str] = []

    with zipfile.ZipFile(path, 'r') as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue

            inner_name = Path(info.filename).name
            inner_ext = Path(inner_name).suffix.lower()
            if inner_ext not in TEXT_EXTENSIONS and inner_ext != '':
                skipped.append(info.filename)
                continue

            try:
                raw = zf.read(info)
                text = decode_text(raw)
                atm, elastic, local_counts = find_lines_from_text(text, info.filename)
                atm_id_lines.extend(atm)
                elastic_lines.extend(elastic)
                for key in ELASTIC_KEYWORDS:
                    counts[key] += local_counts[key]
            except Exception as exc:  # noqa: BLE001
                skipped.append(f'{info.filename} (error: {exc})')

    return atm_id_lines, elastic_lines, counts, skipped


def process_rar(path: Path) -> Tuple[List[str], List[str], Dict[str, int], List[str]]:
    atm_id_lines: List[str] = []
    elastic_lines: List[str] = []
    counts: Dict[str, int] = {key: 0 for key in ELASTIC_KEYWORDS}
    skipped: List[str] = []

    with rarfile.RarFile(path, 'r') as rf:
        for info in rf.infolist():
            if info.isdir():
                continue

            inner_name = Path(info.filename).name
            inner_ext = Path(inner_name).suffix.lower()
            if inner_ext not in TEXT_EXTENSIONS and inner_ext != '':
                skipped.append(info.filename)
                continue

            try:
                raw = rf.read(info)
                text = decode_text(raw)
                atm, elastic, local_counts = find_lines_from_text(text, info.filename)
                atm_id_lines.extend(atm)
                elastic_lines.extend(elastic)
                for key in ELASTIC_KEYWORDS:
                    counts[key] += local_counts[key]
            except Exception as exc:  # noqa: BLE001
                skipped.append(f'{info.filename} (error: {exc})')

    return atm_id_lines, elastic_lines, counts, skipped


def build_reply(
    atm_id_lines: List[str], elastic_lines: List[str], elastic_counts: Dict[str, int]
) -> str:
    # Show only one ATM ID line (first match).
    atm_section = atm_id_lines[0] if atm_id_lines else 'Tidak ditemukan ATM ID :'

    # Show all elastic matches exactly as found (no deduplication).
    if elastic_lines:
        elastic_section = '\n'.join([f'- {line}' for line in elastic_lines])
    else:
        elastic_section = '- Tidak ditemukan keyword Elastic'

    total_elastic = sum(elastic_counts.values())
    summary = (
        'Keterangan:\n'
        f'DF Elastic sebanyak total keyword: {total_elastic}\n'
        f'- 4387700: {elastic_counts["4387700"]}\n'
        f'- Present ERROR, forced to OK: {elastic_counts["Present ERROR, forced to OK"]}'
    )

    return (
        'Hasil Analisa EJ DF Elastic\n\n'
        'ATM ID :\n'
        f'{atm_section}\n\n'
        'Elastic :\n'
        f'{elastic_section}\n\n'
        f'{summary}'
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_group_chat(update):
        await update.message.reply_text(
            'Bot ini hanya aktif di group. Silakan undang bot ke group untuk digunakan.'
        )
        return
    if not is_allowed_group(update):
        await update.message.reply_text(
            'Maaf, bot ini tidak diizinkan aktif di group ini.'
        )
        return

    await update.message.reply_text(
        'Kirim file .zip / .rar / .txt / .jrn / .file, nanti saya analisa keyword:\n'
        '- ATM ID :\n'
        '- 4387700\n'
        '- Present ERROR, forced to OK'
    )


async def groupid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    chat = update.effective_chat
    if message is None or chat is None:
        return
    if not is_group_chat(update):
        await message.reply_text('Command ini hanya bisa dipakai di group.')
        return
    await message.reply_text(f'Group ID: {chat.id}')


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None or message.document is None:
        return
    if not is_group_chat(update):
        await message.reply_text(
            'Bot ini hanya aktif di group. Silakan kirim file dari group.'
        )
        return
    if not is_allowed_group(update):
        await message.reply_text(
            'Maaf, bot ini tidak diizinkan aktif di group ini.'
        )
        return

    document = message.document
    filename = document.file_name or 'uploaded_file'
    ext = Path(filename).suffix.lower()

    with tempfile.TemporaryDirectory() as tmpdir:
        local_path = Path(tmpdir) / filename
        tg_file = await context.bot.get_file(document.file_id)
        await tg_file.download_to_drive(custom_path=str(local_path))

        atm_id_lines: List[str] = []
        elastic_lines: List[str] = []
        elastic_counts: Dict[str, int] = {key: 0 for key in ELASTIC_KEYWORDS}
        skipped: List[str] = []

        try:
            if ext == '.zip':
                atm_id_lines, elastic_lines, elastic_counts, skipped = process_zip(local_path)
            elif ext == '.rar':
                atm_id_lines, elastic_lines, elastic_counts, skipped = process_rar(local_path)
            elif ext in TEXT_EXTENSIONS or ext == '':
                atm_id_lines, elastic_lines, elastic_counts = process_text_file(local_path)
            else:
                await message.reply_text(
                    'Format tidak didukung. Kirim: .zip, .rar, .txt, .jrn, atau .file'
                )
                return
        except rarfile.Error as exc:
            await message.reply_text(
                f'Gagal membaca RAR: {exc}. Pastikan server punya tool unrar/bsdtar.'
            )
            return
        except zipfile.BadZipFile:
            await message.reply_text('File ZIP tidak valid / rusak.')
            return
        except Exception as exc:  # noqa: BLE001
            logger.exception('Error processing file: %s', exc)
            await message.reply_text(f'Terjadi error saat memproses file: {exc}')
            return

    reply = build_reply(atm_id_lines, elastic_lines, elastic_counts)

    # Telegram has max message length ~4096 chars.
    if len(reply) <= 3900:
        await message.reply_text(reply)
    else:
        chunks = [reply[i:i + 3900] for i in range(0, len(reply), 3900)]
        for chunk in chunks:
            await message.reply_text(chunk)

    if skipped:
        skipped_preview = '\n'.join(skipped[:20])
        more = '' if len(skipped) <= 20 else f'\n...dan {len(skipped) - 20} file lain di-skip'
        await message.reply_text(
            'Catatan: beberapa file di dalam arsip di-skip (bukan format teks target):\n'
            f'{skipped_preview}{more}'
        )


def main() -> None:
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token:
        raise RuntimeError('Set env TELEGRAM_BOT_TOKEN terlebih dahulu.')

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('groupid', groupid))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    app.run_polling(close_loop=False)


if __name__ == '__main__':
    main()
