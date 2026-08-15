from .repositories import ReportRepository
from datetime import date


class ReportService:

    @staticmethod
    def get_todays_sales_report(user):

        invoices = ReportRepository.get_todays_sales(user)

        total_sales = sum(
            invoice.total_amount
            for invoice in invoices
        )

        total_invoices = invoices.count()

        return {
            "total_sales": total_sales,
            "total_invoices": total_invoices,
            "invoices": invoices,
        }

    @staticmethod
    def get_monthly_sales_report(user):

        invoices = ReportRepository.get_monthly_sales(user)

        total_sales = sum(
            invoice.total_amount
            for invoice in invoices
        )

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
    def get_top_selling_products_report(user):

        products = ReportRepository.get_top_selling_products(user)

        return {
            "total_products": len(products),
            "products": products,
        }

    @staticmethod
    def get_stock_report(user):

        products = ReportRepository.get_stock_report(user)

        return {
            "total_products": products.count(),
            "products": products,
        }

    @staticmethod
    def get_dashboard_summary(user):

        data = ReportRepository.get_dashboard_summary(user)

        total_sales = sum(
            invoice.total_amount
            for invoice in data["total_sales"]
        )

        return {
            "total_sales": total_sales,
            "total_invoices": data["total_invoices"].count(),
            "total_products": data["total_products"].count(),
            "low_stock_products": data["low_stock_products"].count(),
        }

    @staticmethod
    def get_recent_invoices_report(user):

        invoices = ReportRepository.get_recent_invoices(user)

        return {
            "total_invoices": invoices.count(),
            "invoices": invoices,
        }