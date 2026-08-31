from .models import Invoice, InvoiceItem


class InvoiceRepository:

    @staticmethod
    def get_all(user=None, search=None):
        queryset = Invoice.objects.filter(is_active=True).order_by("-id")

        if user and getattr(user, "is_authenticated", True):
            queryset = queryset.filter(created_by=user)

        if search:
            queryset = queryset.filter(
                invoice_number__icontains=search
            )

        return queryset

    @staticmethod
    def get_by_id(pk, user=None):
        queryset = Invoice.objects.filter(
            pk=pk,
            is_active=True
        )
        if user and getattr(user, "is_authenticated", True):
            queryset = queryset.filter(created_by=user)
        return queryset.first()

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
    def get_all(user=None, invoice_id=None):
        queryset = InvoiceItem.objects.filter(is_active=True).order_by("-id")

        if user and getattr(user, "is_authenticated", True):
            queryset = queryset.filter(created_by=user)

        if invoice_id:
            queryset = queryset.filter(
                invoice_id=invoice_id
            )

        return queryset

    @staticmethod
    def get_by_id(pk, user=None):
        queryset = InvoiceItem.objects.filter(
            pk=pk,
            is_active=True
        )
        if user and getattr(user, "is_authenticated", True):
            queryset = queryset.filter(created_by=user)
        return queryset.first()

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