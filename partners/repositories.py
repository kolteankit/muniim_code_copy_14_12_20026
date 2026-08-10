from .models import Customer, Supplier
from django.db.models import Q


class CustomerRepository:

    @staticmethod
    def get_all(search=None):
        queryset = Customer.objects.filter(is_active=True)

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(customer_code__icontains=search) |
                Q(email__icontains=search) |
                Q(phone__icontains=search)
            )

        return queryset

    @staticmethod
    def get_by_id(customer_id):
        return Customer.objects.filter(
            id=customer_id,
            is_active=True
        ).first()

    @staticmethod
    def create(data):
        return Customer.objects.create(**data)


    @staticmethod
    def update(customer, data):
        for key, value in data.items():
            setattr(customer, key, value)

        customer.save()
        return customer

    @staticmethod
    def delete(customer):
        customer.is_active = False
        customer.save(update_fields=["is_active"])


class SupplierRepository:

    @staticmethod
    def get_all(search=None):
        queryset = Supplier.objects.filter(is_active=True)

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(supplier_code__icontains=search) |
                Q(email__icontains=search) |
                Q(phone__icontains=search)
            )

        return queryset

    @staticmethod
    def get_by_id(supplier_id):
        return Supplier.objects.filter(
            id=supplier_id,
            is_active=True
        ).first()

    @staticmethod
    def create(data):
        return Supplier.objects.create(**data)

    @staticmethod
    def update(supplier, data):
        for key, value in data.items():
            setattr(supplier, key, value)

        supplier.save()
        return supplier

    @staticmethod
    def delete(supplier):
        supplier.is_active = False
        supplier.save(update_fields=["is_active"])