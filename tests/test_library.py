from datetime import date, timedelta
from io import BytesIO

from openpyxl import load_workbook
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.models import Base

ADMIN_PASSWORD = "administrador"


def login_as_admin(client: TestClient) -> None:
    response = client.post(
        "/login",
        data={"username": "administrador", "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 303


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    application = create_app(test_engine)
    with TestClient(application) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def test_category_and_book_crud(client):
    login_as_admin(client)
    response = client.post(
        "/categorias",
        data={"description": "Narrativa", "color": "#52796F", "additional_info": "Ficción"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Narrativa" in response.text

    response = client.post(
        "/libros",
        data={"name": "La casa", "category_id": "1", "additional_info": "Edición revisada"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "La casa" in response.text

    response = client.post(
        "/libros/1/editar",
        data={"name": "La casa azul", "category_id": "1", "additional_info": ""},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "La casa azul" in response.text

    protected_delete = client.post("/categorias/1/eliminar", follow_redirects=True)
    assert "no se puede eliminar" in protected_delete.text.lower()

    deleted_book = client.post("/libros/1/eliminar", follow_redirects=True)
    assert "La casa azul" not in deleted_book.text

    updated_category = client.post(
        "/categorias/1/editar",
        data={"description": "Clásicos", "color": "#A34B35", "additional_info": ""},
        follow_redirects=True,
    )
    assert "Clásicos" in updated_category.text

    deleted_category = client.post("/categorias/1/eliminar", follow_redirects=True)
    assert "Clásicos" not in deleted_category.text


def test_books_can_be_exported_to_excel_with_one_sheet_per_category(client):
    login_as_admin(client)
    client.post(
        "/categorias",
        data={
            "description": "Narrativa/Infantil",
            "color": "#52796F",
            "additional_info": "",
        },
    )
    client.post(
        "/categorias",
        data={"description": "Sin libros", "color": "#A34B35", "additional_info": ""},
    )
    client.post(
        "/libros",
        data={
            "name": "=No ejecutar",
            "category_id": "1",
            "additional_info": "Edición especial",
        },
    )
    client.post("/logout")

    response = client.get("/libros/exportar.xlsx")

    assert response.status_code == 200
    assert response.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert 'attachment; filename="catalogo-biblioteca.xlsx"' in response.headers[
        "content-disposition"
    ]
    workbook = load_workbook(BytesIO(response.content))
    assert workbook.sheetnames == ["Narrativa_Infantil", "Sin libros"]
    sheet = workbook["Narrativa_Infantil"]
    assert [sheet.cell(row=1, column=column).value for column in (1, 2)] == [
        "Nombre",
        "Datos adicionales",
    ]
    assert [sheet.cell(row=2, column=column).value for column in (1, 2)] == [
        "=No ejecutar",
        "Edición especial",
    ]
    assert sheet["A2"].data_type == "s"
    assert workbook["Sin libros"].max_row == 1


def test_background_image_is_available(client):
    response = client.get("/static/fondo-biblioteca.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"


def test_contact_page_shows_location_and_opening_hours(client):
    response = client.get("/contacto")

    assert response.status_code == 200
    assert 'class="contact-page"' in response.text
    assert "/media/DJI_0285.MP4" in response.text
    assert "Norberto de la Riestra esquina Ortiz de Ocampo" in response.text
    assert "Barrio Parque de la Rivera" in response.text
    for day in ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes"):
        assert day in response.text
        assert "9 a.m.–7:30 p.m." in response.text
    for day in ("Sábado", "Domingo"):
        assert day in response.text
        assert "Cerrado" in response.text
    assert 'href="/contacto">Contacto</a>' in response.text


def test_contact_background_video_is_served_only_for_contact_page(client):
    books_response = client.get("/libros")
    assert "/media/DJI_0285.MP4" not in books_response.text

    video_response = client.head("/media/DJI_0285.MP4")
    assert video_response.status_code == 200
    assert video_response.headers["content-type"] == "video/mp4"


def test_activities_page_shows_schedule_in_tables_and_pdf_is_removed(client):
    response = client.get("/actividades")

    assert response.status_code == 200
    assert "Grilla de actividades 2026" in response.text
    assert "href=\"/actividades\">Actividades</a>" in response.text
    assert "Entrenamiento funcional (+15 años)" in response.text
    assert "Aprendiendo inglés a través del arte (6 a 10 años)" in response.text
    assert "Punto digital / validación de app Mi Argentina" in response.text
    assert 'class="activity-table"' in response.text
    assert "<iframe" not in response.text
    assert ".pdf" not in response.text

    pdf_response = client.get(
        "/media/GRILLA ACTIVIDADES 2026 - PARQUES EDUCATIVOS y CEBs .docx.pdf"
    )
    assert pdf_response.status_code == 404


def test_invalid_category_color_is_rejected(client):
    login_as_admin(client)
    response = client.post(
        "/categorias",
        data={"description": "Historia", "color": "verde", "additional_info": ""},
    )
    assert response.status_code == 422
    assert "formato hexadecimal" in response.text


def test_book_requires_existing_category(client):
    login_as_admin(client)
    response = client.post(
        "/libros",
        data={"name": "Sin categoría", "category_id": "999", "additional_info": ""},
    )
    assert response.status_code == 422
    assert "categoría válida" in response.text


def test_book_search_accepts_empty_category_filter(client):
    login_as_admin(client)
    client.post(
        "/categorias",
        data={"description": "Narrativa", "color": "#52796F", "additional_info": ""},
    )
    client.post(
        "/libros",
        data={
            "name": "El universo escondido",
            "category_id": "1",
            "additional_info": "",
        },
    )

    response = client.get(
        "/libros", params={"q": "universo", "categoria": ""}
    )

    assert response.status_code == 200
    assert "El universo escondido" in response.text

    invalid_category = client.get(
        "/libros", params={"q": "universo", "categoria": "no-es-un-numero"}
    )
    assert invalid_category.status_code == 422


def test_guest_can_view_but_cannot_modify_catalog(client):
    listing = client.get("/libros")
    assert listing.status_code == 200
    assert "Universo Este" in listing.text
    assert "Parque educativo Este" in listing.text
    assert "Universo Este</span><br><span" in listing.text
    assert "styles.css?v=3" in listing.text
    assert "/static/universo-este-logo.png" in listing.text
    logo = client.get("/static/universo-este-logo.png")
    assert logo.status_code == 200
    assert logo.headers["content-type"] == "image/png"
    assert "Iniciar sesión" in listing.text
    assert "Nuevo libro" not in listing.text

    categories = client.get("/categorias")
    assert categories.status_code == 200
    assert "Universo Este" in categories.text
    assert "Parque educativo Este" in categories.text

    login = client.get("/login")
    assert login.status_code == 200
    assert "Universo Este" in login.text
    assert "Parque educativo Este" in login.text

    response = client.post(
        "/categorias",
        data={"description": "Narrativa", "color": "#52796F", "additional_info": ""},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/login"

    response = client.get("/libros/nuevo", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_regular_user_cannot_modify_catalog(client):
    login_as_admin(client)
    client.post(
        "/categorias",
        data={"description": "Narrativa", "color": "#52796F", "additional_info": ""},
    )
    client.post(
        "/libros",
        data={"name": "La casa", "category_id": "1", "additional_info": ""},
    )
    client.post("/logout")
    response = client.post(
        "/login",
        data={"username": "usuario", "password": "usuario"},
        follow_redirects=False,
    )
    assert response.status_code == 303

    listing = client.get("/categorias")
    assert listing.status_code == 200
    assert "Nueva categoría" not in listing.text
    assert "Editar" not in listing.text
    assert "Eliminar" not in listing.text
    book_listing = client.get("/libros")
    assert "Nuevo libro" not in book_listing.text
    assert "Editar" not in book_listing.text
    assert "Eliminar" not in book_listing.text

    denied_writes = [
        client.post(
            "/categorias",
            data={"description": "Narrativa", "color": "#52796F", "additional_info": ""},
        ),
        client.post(
            "/categorias/1/editar",
            data={"description": "Nueva", "color": "#52796F", "additional_info": ""},
        ),
        client.post("/categorias/1/eliminar"),
        client.post(
            "/libros",
            data={"name": "Otro libro", "category_id": "1", "additional_info": ""},
        ),
        client.post(
            "/libros/1/editar",
            data={"name": "Otro nombre", "category_id": "1", "additional_info": ""},
        ),
        client.post("/libros/1/eliminar"),
    ]
    assert [response.status_code for response in denied_writes] == [403] * 6

    assert client.get("/usuarios").status_code == 404


def test_only_two_fixed_accounts_can_log_in(client):
    user_login = client.post(
        "/login",
        data={"username": "usuario", "password": "usuario"},
        follow_redirects=False,
    )
    assert user_login.status_code == 303
    client.post("/logout")

    admin_login = client.post(
        "/login",
        data={"username": "administrador", "password": "administrador"},
        follow_redirects=False,
    )
    assert admin_login.status_code == 303
    client.post("/logout")

    invalid_login = client.post(
        "/login",
        data={"username": "otro", "password": "otro"},
        follow_redirects=False,
    )
    assert invalid_login.status_code == 401

    assert client.get("/usuarios").status_code == 404


def test_header_displays_username_without_role(client):
    login_as_admin(client)
    page = client.get("/libros")
    assert page.text.count("administrador") == 1
    assert "Administrador" not in page.text


def test_admin_can_register_and_return_a_loan(client):
    login_as_admin(client)
    client.post(
        "/categorias",
        data={"description": "Narrativa", "color": "#52796F", "additional_info": ""},
    )
    client.post(
        "/libros",
        data={"name": "La casa", "category_id": "1", "additional_info": ""},
    )

    form = client.get("/prestamos/libros/1/nuevo")
    assert form.status_code == 200
    assert "devolución será el" in form.text

    created = client.post(
        "/prestamos/libros/1",
        data={"borrower_name": "María Pérez", "borrower_dni": "12345678"},
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert "María Pérez" in created.text
    assert "12345678" in created.text
    expected_due_date = (date.today() + timedelta(days=7)).strftime("%d/%m/%Y")
    assert expected_due_date in created.text

    books = client.get("/libros")
    assert f"Prestado hasta {expected_due_date}" in books.text
    assert "Prestar" not in books.text

    repeated_loan = client.post(
        "/prestamos/libros/1",
        data={"borrower_name": "Otra persona", "borrower_dni": "87654321"},
        follow_redirects=True,
    )
    assert "Este libro ya tiene un préstamo activo." in repeated_loan.text

    protected_delete = client.post("/libros/1/eliminar", follow_redirects=True)
    assert "No se puede eliminar un libro que tiene un préstamo activo." in protected_delete.text

    returned = client.post("/prestamos/1/devolver", follow_redirects=True)
    assert "Libro marcado como devuelto." in returned.text
    assert "Devuelto el" in returned.text
    assert "Prestar" in client.get("/libros").text


def test_only_admin_can_access_loan_operations(client):
    response = client.get("/prestamos", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"

    client.post(
        "/login",
        data={"username": "usuario", "password": "usuario"},
        follow_redirects=False,
    )
    assert client.get("/prestamos").status_code == 403
    assert client.get("/prestamos/libros/1/nuevo").status_code == 403
    assert client.post(
        "/prestamos/libros/1",
        data={"borrower_name": "Persona", "borrower_dni": "12345678"},
    ).status_code == 403
    assert client.post("/prestamos/1/devolver").status_code == 403


def test_loan_requires_name_and_dni(client):
    login_as_admin(client)
    client.post(
        "/categorias",
        data={"description": "Narrativa", "color": "#52796F", "additional_info": ""},
    )
    client.post(
        "/libros",
        data={"name": "La casa", "category_id": "1", "additional_info": ""},
    )

    missing_name = client.post(
        "/prestamos/libros/1",
        data={"borrower_name": " ", "borrower_dni": "12345678"},
    )
    assert missing_name.status_code == 422
    assert "Escribe el nombre" in missing_name.text

    missing_dni = client.post(
        "/prestamos/libros/1",
        data={"borrower_name": "María Pérez", "borrower_dni": " "},
    )
    assert missing_dni.status_code == 422
    assert "Escribe el DNI" in missing_dni.text