from io import BytesIO
import re

from openpyxl.cell.cell import Cell
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from app.models import Book, Category

INVALID_SHEET_CHARACTERS = re.compile(r"[\[\]:*?/\\]")


def _unique_sheet_name(description: str, used_names: set[str]) -> str:
    base = INVALID_SHEET_CHARACTERS.sub("_", description).strip("'") or "Categoría"
    base = base[:31]
    name = base
    suffix_number = 2
    while name.casefold() in used_names:
        suffix = f"_{suffix_number}"
        name = f"{base[:31 - len(suffix)]}{suffix}"
        suffix_number += 1
    used_names.add(name.casefold())
    return name


def _write_text(cell: Cell, value: str) -> None:
    cell.value = value
    cell.data_type = "s"


def create_category_workbook(
    categories: list[Category], books: list[Book]
) -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)
    books_by_category: dict[int, list[Book]] = {category.id: [] for category in categories}
    for book in books:
        books_by_category.setdefault(book.category_id, []).append(book)

    used_names: set[str] = set()
    for category in categories:
        worksheet = workbook.create_sheet(
            _unique_sheet_name(category.description, used_names)
        )
        for column, heading in enumerate(("Nombre", "Datos adicionales"), start=1):
            _write_text(worksheet.cell(row=1, column=column), heading)
            worksheet.cell(row=1, column=column).font = Font(bold=True, color="FFFFFF")
            worksheet.cell(row=1, column=column).fill = PatternFill(
                fill_type="solid", fgColor=category.color.lstrip("#")
            )

        for row, book in enumerate(books_by_category.get(category.id, []), start=2):
            _write_text(worksheet.cell(row=row, column=1), book.name)
            _write_text(worksheet.cell(row=row, column=2), book.additional_info)

        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = f"A1:B{max(1, worksheet.max_row)}"
        worksheet.column_dimensions["A"].width = 38
        worksheet.column_dimensions["B"].width = 60

    if not categories:
        worksheet = workbook.create_sheet("Sin categorías")
        _write_text(worksheet.cell(row=1, column=1), "No hay categorías")

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
