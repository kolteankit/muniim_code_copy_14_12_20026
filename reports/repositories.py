from datetime import date
from decimal import Decimal
from django.db.models import Sum, F, Q, Value, IntegerField
from django.db.models.functions import Coalesce

from sales.models import Invoice, InvoiceItem
from catalog.models import Product
from inventory.models import StockBalance


class ReportRepository:

    @staticmethod
    def get_todays_sales(business_id):
        return Invoice.objects.filter(
            business_id=business_id,
            invoice_date=date.today(),
            is_active=True,
        ).select_related("customer", "location")

    @staticmethod
    def get_monthly_sales(business_id):
        today = date.today()
        return Invoice.objects.filter(
            business_id=business_id,
            invoice_date__year=today.year,
            invoice_date__month=today.month,
            is_active=True,
        ).select_related("customer", "location")

    @staticmethod
    def get_top_selling_products(business_id):
        return (
            InvoiceItem.objects.filter(
                invoice__business_id=business_id,
                invoice__is_active=True,
                is_active=True,
            )
            .values("product__id", "product__name")
            .annotate(total_quantity=Sum("quantity"))
            .order_by("-total_quantity")
        )

    @staticmethod
    def get_stock_report(business_id):
        return (
            Product.objects.filter(
                business_id=business_id,
                is_active=True,
            )
            .annotate(
                total_stock=Coalesce(
                    Sum(
                        "stock_balances__quantity",
                        filter=Q(stock_balances__is_active=True),
                    ),
                    Value(0),
                    output_field=IntegerField(),
                )
            )
            .order_by("name")
        )

    @staticmethod
    def get_dashboard_summary(business_id):
        invoices = Invoice.objects.filter(
            business_id=business_id,
            is_active=True,
        )
        total_sales = invoices.aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
        total_invoices = invoices.count()

        products_with_stock = Product.objects.filter(
            business_id=business_id,
            is_active=True,
        ).annotate(
            total_stock=Coalesce(
                Sum(
                    "stock_balances__quantity",
                    filter=Q(stock_balances__is_active=True),
                ),
                Value(0),
                output_field=IntegerField(),
            )
        )
        total_products = products_with_stock.count()
        low_stock_products = products_with_stock.filter(total_stock__lte=F("reorder_level")).count()

        return {
            "total_sales": total_sales,
            "total_invoices": total_invoices,
            "total_products": total_products,
            "low_stock_products": low_stock_products,
        }

    @staticmethod
    def get_recent_invoices(business_id):
        return Invoice.objects.filter(
            business_id=business_id,
            is_active=True,
        ).select_related("customer", "location").order_by("-created_at")[:10]