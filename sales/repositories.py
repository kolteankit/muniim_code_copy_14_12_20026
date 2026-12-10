from .models import Invoice, InvoiceItem, InvoiceTax, SaleStatus, Tax


class TaxRepository:
    @staticmethod
    def get_all(business_id, search=None):
        queryset = Tax.objects.filter(
            business_id=business_id,
            is_active=True,
        ).order_by("name", "rate")

        if search:
            queryset = queryset.filter(name__icontains=search)

        return queryset

    @staticmethod
    def get_by_id(pk, business_id):
        return Tax.objects.filter(
            pk=pk,
            business_id=business_id,
            is_active=True,
        ).first()

    @staticmethod
    def create(data, business_id, user=None):
        data["business_id"] = business_id
        if user:
            data["created_by"] = user
        return Tax.objects.create(**data)

    @staticmethod
    def update(tax, data, user=None):
        for key, value in data.items():
            setattr(tax, key, value)
        if user:
            tax.updated_by = user
        tax.save()
        return tax

    @staticmethod
    def delete(tax, user=None):
        tax.is_active = False
        update_fields = ["is_active", "updated_at"]
        if user:
            tax.updated_by = user
            update_fields.append("updated_by")
        tax.save(update_fields=update_fields)


class InvoiceRepository:
    @staticmethod
    def get_all(business_id, search=None, location_id=None):
        queryset = Invoice.objects.filter(
            business_id=business_id,
            is_active=True,
        ).select_related("customer", "location").prefetch_related(
            "items__product", "items__batch", "taxes__tax"
        ).order_by("-invoice_date", "-created_at")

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
        ).select_related("customer", "location").prefetch_related(
            "items__product", "items__batch", "taxes__tax"
        ).first()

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