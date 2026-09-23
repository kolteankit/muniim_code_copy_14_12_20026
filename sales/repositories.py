from .models import Invoice, InvoiceItem, SaleStatus


class InvoiceRepository:
    @staticmethod
    def get_all(business_id, search=None, location_id=None):
        queryset = Invoice.objects.filter(
            business_id=business_id,
            is_active=True,
        ).select_related("customer", "location").prefetch_related("items__product", "items__batch").order_by("-invoice_date", "-created_at")

        if location_id:
            queryset = queryset.filter(location_id=location_id)
        if search:
            queryset = queryset.filter(invoice_number__icontains=search)

        return queryset

    @staticmethod
    def get_by_id(pk, business_id):
        return Invoice.objects.filter(
            pk=pk,
            business_id=business_id,
            is_active=True,
        ).select_related("customer", "location").prefetch_related("items__product", "items__batch").first()

    @staticmethod
    def create(data, business_id, user=None):
        data["business_id"] = business_id
        if user:
            data["created_by"] = user
        return Invoice.objects.create(**data)

    @staticmethod
    def update(invoice, data, user=None):
        for key, value in data.items():
            setattr(invoice, key, value)
        if user:
            invoice.updated_by = user
        invoice.save()
        return invoice

    @staticmethod
    def delete(invoice):
        invoice.is_active = False
        invoice.sale_status = SaleStatus.CANCELLED
        invoice.save(update_fields=["is_active", "sale_status", "updated_at"])


class InvoiceItemRepository:
    @staticmethod
    def get_all(business_id, invoice_id=None):
        queryset = InvoiceItem.objects.filter(
            invoice__business_id=business_id,
            is_active=True,
        ).select_related("product", "invoice", "batch").order_by("created_at")

        if invoice_id:
            queryset = queryset.filter(invoice_id=invoice_id)

        return queryset

    @staticmethod
    def get_by_id(pk, business_id):
        return InvoiceItem.objects.filter(
            pk=pk,
            invoice__business_id=business_id,
            is_active=True,
        ).select_related("product", "invoice", "batch").first()

    @staticmethod
    def create(data, user=None):
        if user:
            data["created_by"] = user
        return InvoiceItem.objects.create(**data)

    @staticmethod
    def update(item, data, user=None):
        for key, value in data.items():
            setattr(item, key, value)
        if user:
            item.updated_by = user
        item.save()
        return item

    @staticmethod
    def delete(item):
        item.is_active = False
        item.save(update_fields=["is_active"])