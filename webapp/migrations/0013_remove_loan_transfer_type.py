from django.db import migrations, models


def convert_loan_books(apps, schema_editor):
    Book = apps.get_model("webapp", "Book")
    Book.objects.filter(transfer_type="loan").update(transfer_type="exchange")


class Migration(migrations.Migration):
    dependencies = [
        ("webapp", "0012_book_book_file"),
    ]

    operations = [
        migrations.RunPython(convert_loan_books, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="book",
            name="transfer_type",
            field=models.CharField(
                choices=[
                    ("exchange", "Обмен"),
                    ("gift", "Подарок"),
                    ("sale", "Продажа"),
                ],
                default="exchange",
                max_length=20,
                verbose_name="Тип передачи",
            ),
        ),
    ]
