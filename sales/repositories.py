from .models import Invoice, InvoiceItem


class InvoiceRepository:

    @staticmethod
    def get_all(search=None):
        queryset = Invoice.objects.filter(is_active=True).order_by("-id")

        if search:
            queryset = queryset.filter(
                invoice_number__icontains=search
            )

        return queryset

    @staticmethod
    def get_by_id(pk):
        try:
            return Invoice.objects.get(
                pk=pk,
                is_active=True
            )
        except Invoice.DoesNotExist:
            return None

    @staticmethod
    def create(data):
        return Invoice.objects.create(**data)

    @staticmethod
    def update(invoice, data):
        for key, value in data.items():
            setattr(invoice, key, value)

        invoice.save()
        return invoice

    @staticmethod
    def delete(invoice):
        invoice.is_active = False
        invoice.save(update_fields=["is_active"])


class InvoiceItemRepository:

    @staticmethod
    def get_all(invoice_id=None):
        queryset = InvoiceItem.objects.filter(is_active=True).order_by("-id")

        if invoice_id:
            queryset = queryset.filter(
                invoice_id=invoice_id
            )

        return queryset

    @staticmethod
    def get_by_id(pk):
        try:
            return InvoiceItem.objects.get(
                pk=pk,
                is_active=True
            )
        except InvoiceItem.DoesNotExist:
            return None

    @staticmethod
    def create(data):
        return InvoiceItem.objects.create(**data)

    @staticmethod
    def update(item, data):
        for key, value in data.items():
            setattr(item, key, value)

        item.save()
        return item

    @staticmethod
    def delete(item):
        item.is_active = False
        item.save(update_fields=["is_active"])