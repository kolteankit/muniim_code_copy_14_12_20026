from datetime import date

from django.db.models import Sum, F
from sales.models import Invoice, InvoiceItem
from catalog.models import Product


class ReportRepository:

    @staticmethod
    def get_todays_sales(user):
        return Invoice.objects.filter(
            invoice_date=date.today(),
            is_active=True,
            created_by=user,
        )

    @staticmethod
    def get_monthly_sales(user):

        today = date.today()

        return Invoice.objects.filter(
            invoice_date__year=today.year,
            invoice_date__month=today.month,
            is_active=True,
            created_by=user,
        )

    @staticmethod
    def get_top_selling_products(user):

        return (
            InvoiceItem.objects.filter(
                is_active=True,
                invoice__is_active=True,
                invoice__created_by=user,
            )
            .values(
                "product__id",
                "product__name",
            )
            .annotate(
                total_quantity=Sum("quantity")
            )
            .order_by("-total_quantity")
        )

    @staticmethod
    def get_stock_report(user):

        return Product.objects.filter(
            is_active=True,
            created_by=user,
        ).order_by("name")

    @staticmethod
    def get_dashboard_summary(user):

        return {
            "total_sales": Invoice.objects.filter(
                is_active=True,
                created_by=user,
            ),

            "total_invoices": Invoice.objects.filter(
                is_active=True,
                created_by=user,
            ),

            "total_products": Product.objects.filter(
                is_active=True,
                created_by=user,
            ),

            "low_stock_products": Product.objects.filter(
                is_active=True,
                created_by=user,
                current_stock__lte=F("reorder_level"),
            ),
        }

    @staticmethod
    def get_recent_invoices(user):

        return Invoice.objects.filter(
            is_active=True,
            created_by=user,
        ).order_by(
            "-created_at"
        )[:10]