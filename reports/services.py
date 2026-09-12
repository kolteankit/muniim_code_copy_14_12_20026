from datetime import date
from decimal import Decimal
from .repositories import ReportRepository


class ReportService:

    @staticmethod
    def get_todays_sales_report(business_id):
        invoices = ReportRepository.get_todays_sales(business_id)
        total_sales = sum((invoice.total_amount for invoice in invoices), Decimal("0.00"))
        total_invoices = invoices.count()

        return {
            "total_sales": total_sales,
            "total_invoices": total_invoices,
            "invoices": invoices,
        }

    @staticmethod
    def get_monthly_sales_report(business_id):
        invoices = ReportRepository.get_monthly_sales(business_id)
        total_sales = sum((invoice.total_amount for invoice in invoices), Decimal("0.00"))
        total_invoices = invoices.count()
        today = date.today()

        return {
            "month": today.strftime("%B"),
            "year": today.year,
            "total_sales": total_sales,
            "total_invoices": total_invoices,
            "invoices": invoices,
        }

    @staticmethod
    def get_top_selling_products_report(business_id):
        products = list(ReportRepository.get_top_selling_products(business_id))
        return {
            "total_products": len(products),
            "products": products,
        }

    @staticmethod
    def get_stock_report(business_id):
        products = ReportRepository.get_stock_report(business_id)
        return {
            "total_products": products.count(),
            "products": products,
        }

    @staticmethod
    def get_dashboard_summary(business_id):
        return ReportRepository.get_dashboard_summary(business_id)

    @staticmethod
    def get_recent_invoices_report(business_id):
        invoices = ReportRepository.get_recent_invoices(business_id)
        return {
            "total_invoices": invoices.count(),
            "invoices": invoices,
        }