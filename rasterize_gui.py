import os
import sys
import argparse
import logging

try:
    import pymupdf
except ImportError:
    pymupdf = None

import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox, ttk


def setup_logger(log_file=None, quiet=False):
    """Настройка логгера"""
    logger = logging.getLogger('rasterize')
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    if quiet and log_file:
        # Тихий режим: только в файл
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)
    elif log_file:
        # Обычный режим: и в консоль, и в файл
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(logging.Formatter('%(message)s'))
        logger.addHandler(console_handler)

        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)
    else:
        # Только консоль
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(logging.Formatter('%(message)s'))
        logger.addHandler(console_handler)

    return logger


def rasterize_pdf(input_pdf, output_base, dpi, split_pages=False, logger=None, progress_callback=None):
    """
    Растеризует PDF файл.
    """
    try:
        doc = pymupdf.open(input_pdf)
        if doc.needs_pass:
            doc.close()
            return False, [], "Ошибка: PDF защищён паролем. Обработка защищённых файлов не поддерживается."
        if len(doc) == 0:
            doc.close()
            return False, [], "Ошибка: в PDF нет страниц."
        zoom = dpi / 72.0
        mat = pymupdf.Matrix(zoom, zoom)

        total_pages = len(doc)
        created_files = []

        if total_pages == 1:
            split_pages = False

        if split_pages:
            for i in range(total_pages):
                if progress_callback:
                    progress_callback(i + 1, total_pages, f"Обрабатывается страница {i + 1} из {total_pages}...")
                elif logger:
                    logger.info(f"Обрабатывается страница {i + 1} из {total_pages}...")

                page = doc[i]
                rect = page.rect

                new_doc = pymupdf.open()
                new_page = new_doc.new_page(width=rect.width, height=rect.height)

                pix = page.get_pixmap(matrix=mat, alpha=False)
                new_page.insert_image(new_page.rect, pixmap=pix)

                output_file = f"{output_base}_{i + 1}.pdf"
                new_doc.save(output_file, garbage=4, deflate=True)
                new_doc.close()
                created_files.append(output_file)
        else:
            if progress_callback:
                progress_callback(0, total_pages, "Подготовка...")

            new_doc = pymupdf.open()

            for i in range(total_pages):
                if progress_callback:
                    progress_callback(i + 1, total_pages, f"Обрабатывается страница {i + 1} из {total_pages}...")
                elif logger:
                    logger.info(f"Обрабатывается страница {i + 1} из {total_pages}...")

                page = doc[i]
                rect = page.rect

                pix = page.get_pixmap(matrix=mat, alpha=False)

                new_page = new_doc.new_page(width=rect.width, height=rect.height)
                new_page.insert_image(new_page.rect, pixmap=pix)

            if progress_callback:
                progress_callback(total_pages, total_pages, "Сохранение файла...")

            output_file = f"{output_base}.pdf"
            new_doc.save(output_file, garbage=4, deflate=True)
            new_doc.close()
            created_files.append(output_file)

        doc.close()
        return True, created_files, "Файл(ы) успешно преобразованы в растр!"
    except Exception as e:
        error_msg = f"Ошибка при обработке: {str(e)}"
        if logger:
            logger.error(error_msg)
        return False, [], error_msg


def gui_mode():
    """Запуск в режиме GUI"""
    root = tk.Tk()
    root.withdraw()

    try:
        # 1. Выбор исходного файла
        input_file = filedialog.askopenfilename(
            title="Выберите исходный PDF-файл (генплан)",
            filetypes=[("PDF файлы", "*.pdf"), ("Все файлы", "*.*")]
        )
        if not input_file:
            return

        # 2. Запрос DPI
        dpi = simpledialog.askinteger(
            "Разрешение (DPI)",
            "Введите разрешение для растеризации:\n(рекомендуется 200–300 для лазерной печати)",
            initialvalue=250,
            minvalue=72,
            maxvalue=600
        )
        if dpi is None:
            return

        # 3. Запрос разбивки на страницы
        split_pages = messagebox.askyesno(
            "Разбивка на страницы",
            "Разбить PDF на отдельные файлы по страницам?\n\n"
            "Да - каждая страница будет сохранена как отдельный PDF\n"
            "Нет - все страницы будут в одном PDF файле"
        )

        # 4. Выбор места сохранения
        base_name = os.path.splitext(os.path.basename(input_file))[0]
        default_dir = os.path.dirname(input_file)

        if split_pages:
            output_dir = filedialog.askdirectory(
                title="Выберите папку для сохранения файлов",
                initialdir=default_dir
            )
            if not output_dir:
                return
            output_base = os.path.join(output_dir, f"{base_name}_{dpi}dpi")
        else:
            default_output_name = f"{base_name}_{dpi}dpi.pdf"
            output_file = filedialog.asksaveasfilename(
                title="Сохранить растеровый PDF как",
                initialdir=default_dir,
                initialfile=default_output_name,
                defaultextension=".pdf",
                filetypes=[("PDF файлы", "*.pdf")]
            )
            if not output_file:
                return
            output_base = os.path.splitext(output_file)[0]

        # 5. Создаем окно прогресса
        progress_window = tk.Toplevel(root)
        progress_window.title("Обработка PDF")
        progress_window.geometry("400x120")
        progress_window.resizable(False, False)

        progress_window.update_idletasks()
        x = (progress_window.winfo_screenwidth() // 2) - 200
        y = (progress_window.winfo_screenheight() // 2) - 60
        progress_window.geometry(f"+{x}+{y}")

        status_label = tk.Label(progress_window, text="Подготовка...", font=("Arial", 10))
        status_label.pack(pady=(20, 10))

        progress_bar = ttk.Progressbar(
            progress_window,
            orient="horizontal",
            length=350,
            mode="determinate"
        )
        progress_bar.pack(pady=(0, 20))

        def progress_callback(current, total, status):
            status_label.config(text=status)
            progress = (current / total) * 100 if total > 0 else 0
            progress_bar['value'] = progress
            progress_window.update()

        # 6. Запуск обработки
        success, created_files, message = rasterize_pdf(
            input_file, output_base, dpi, split_pages, progress_callback=progress_callback
        )

        # Закрываем окно прогресса
        progress_window.destroy()

        # 7. Показ результата
        if success:
            files_info = "\n".join([os.path.basename(f) for f in created_files])
            messagebox.showinfo(
                "Готово",
                f"{message}\n\nСоздано файлов: {len(created_files)}\n\n{files_info}"
            )
        else:
            messagebox.showerror("Ошибка", message)

    finally:
        # ВАЖНО: Явно закрываем все окна tkinter
        root.destroy()
        sys.exit(0)


def _pause():
    """Пауза перед закрытием окна консоли (двойной клик по .exe)."""
    try:
        input("\nНажмите Enter для выхода...")
    except EOFError:
        pass


def console_mode(args):
    """Запуск в режиме командной строки"""
    base_name = os.path.splitext(os.path.basename(args.inputFile))[0]
    output_dir = os.path.dirname(args.inputFile) or "."

    if args.output:
        try:
            os.makedirs(args.output, exist_ok=True)
        except OSError as e:
            print(f"Ошибка: не удалось создать папку вывода '{args.output}': {e}")
            if not args.quiet:
                _pause()
            sys.exit(1)
        output_base = os.path.join(args.output, f"{base_name}_{args.dpi}dpi")
    else:
        output_base = os.path.join(output_dir, f"{base_name}_{args.dpi}dpi")

    # Настройка логгера
    log_file = None
    if args.quiet:
        # В тихом режиме пишем лог в файл
        log_file = os.path.join(args.output if args.output else output_dir, "rasterize_log.txt")

    logger = setup_logger(log_file=log_file, quiet=args.quiet)

    logger.info(f"Обработка файла: {args.inputFile}")
    logger.info(f"Разрешение: {args.dpi} DPI")
    logger.info(f"Разбивка на страницы: {'Да' if args.split else 'Нет'}")
    if not (72 <= args.dpi <= 600):
        logger.info(f"Внимание: DPI {args.dpi} вне рекомендуемого диапазона 72-600.")
    logger.info("")

    def progress_callback(current, total, status):
        logger.info(status)

    success, created_files, message = rasterize_pdf(
        args.inputFile, output_base, args.dpi, args.split, logger, progress_callback
    )

    if success:
        logger.info("")
        logger.info(message)
        logger.info(f"Создано файлов: {len(created_files)}")
        for f in created_files:
            logger.info(f"  - {f}")
    else:
        logger.error(message)
        if not args.quiet:
            _pause()
        sys.exit(1)

    # В тихом режиме закрываем сразу
    if args.quiet:
        sys.exit(0)
    # Иначе ждем нажатия Enter
    else:
        _pause()
        sys.exit(0)


def valid_dpi(value):
    """Проверка диапазона DPI на этапе парсинга аргументов."""
    try:
        dpi = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"DPI должен быть целым числом, получено: {value!r}")
    if not (1 <= dpi <= 2400):
        raise argparse.ArgumentTypeError(f"DPI {dpi} вне допустимого диапазона 1-2400")
    return dpi


def main():
    # Парсинг аргументов командной строки
    parser = argparse.ArgumentParser(
        description="Растеризация PDF файлов для быстрой печати",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Запуск в режиме GUI (без аргументов)
  python rasterize_gui.py

  # Растеризация в единый файл с DPI 300
  python rasterize_gui.py --dpi 300 --input plan.pdf

  # Разбивка на отдельные страницы
  python rasterize_gui.py --dpi 250 --input plan.pdf --split

  # Указать папку для вывода
  python rasterize_gui.py --dpi 200 --input plan.pdf --output ./rasterized

  # Тихий режим (лог в файл)
  python rasterize_gui.py --dpi 250 --input plan.pdf --quiet
        """
    )

    parser.add_argument("--dpi", type=valid_dpi, default=250, help="Разрешение растеризации в DPI (по умолчанию: 250, рекомендуется 200-300)")
    parser.add_argument("--input", dest="inputFile", type=str, help="Путь к исходному PDF файлу")
    parser.add_argument("--split", action="store_true", help="Разбить PDF на отдельные файлы по страницам")
    parser.add_argument("--output", type=str, help="Папка для сохранения результатов")
    parser.add_argument("--quiet", action="store_true", help="Тихий режим (вывод только в лог-файл)")

    args = parser.parse_args()

    # Если указан inputFile - работаем в консольном режиме
    if args.inputFile:
        if not os.path.isfile(args.inputFile):
            print(f"Ошибка: Файл не найден: {args.inputFile}")
            if not args.quiet:
                _pause()
            sys.exit(1)

        console_mode(args)
    else:
        # Иначе запускаем GUI
        gui_mode()


if __name__ == "__main__":
    if pymupdf is None:
        print("Ошибка: Не найдена библиотека PyMuPDF.")
        print("\nОткройте командную строку и выполните:")
        print("pip install PyMuPDF")
        sys.exit(1)

    main()