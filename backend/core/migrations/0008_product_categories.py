import django.db.models.deletion
from django.db import migrations, models

OLD_CATEGORY_LABELS = {
    "award": "Award",
    "speaking_slot": "Speaking Slot",
    "exhibition": "Exhibition",
    "item": "Item",
    "certificate": "Certificate",
}


def copy_categories_into_table(apps, schema_editor):
    ProductCategory = apps.get_model("core", "ProductCategory")
    Product = apps.get_model("core", "Product")
    categories = {}
    for product in Product.objects.all():
        label = OLD_CATEGORY_LABELS.get(product.category, product.category)
        if label not in categories:
            categories[label] = ProductCategory.objects.get_or_create(name=label)[0]
        product.category_link = categories[label]
        product.save(update_fields=["category_link"])


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0007_comment_product_history"),
    ]

    operations = [
        migrations.CreateModel(
            name="ProductCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80, unique=True)),
                ("active", models.BooleanField(default=True)),
            ],
            options={
                "verbose_name_plural": "product categories",
                "ordering": ["name"],
            },
        ),
        migrations.AddField(
            model_name="product",
            name="category_link",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, to="core.productcategory"),
        ),
        migrations.RunPython(copy_categories_into_table),
        migrations.RemoveField(
            model_name="product",
            name="category",
        ),
        migrations.RenameField(
            model_name="product",
            old_name="category_link",
            new_name="category",
        ),
        migrations.AlterField(
            model_name="product",
            name="category",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="products", to="core.productcategory"),
        ),
    ]
