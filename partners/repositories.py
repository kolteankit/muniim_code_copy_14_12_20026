from .models import Customer, Supplier
from django.db.models import Q


class CustomerRepository:
    @staticmethod
    def get_all(business_id, search=None):
        queryset = Customer.objects.filter(business_id=business_id, is_active=True)
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(customer_code__icontains=search) |
                Q(email__icontains=search) |
                Q(phone__icontains=search)
            )
        return queryset

    @staticmethod
    def get_by_id(customer_id, business_id):
        return Customer.objects.filter(
            id=customer_id,
            business_id=business_id,
            is_active=True,
        ).first()

    @staticmethod
    def create(data, business_id, user=None):
        return Customer.objects.create(
            **data,
            business_id=business_id,
            created_by=user,
            is_active=True,
        )

    @staticmethod
    def update(customer, data, user=None):
        for key, value in data.items():
            setattr(customer, key, value)
        if user:
            customer.updated_by = user
        customer.save()
        return customer

    @staticmethod
    def delete(customer):
        customer.is_active = False
        customer.save(update_fields=["is_active"])


class SupplierRepository:
    @staticmethod
    def get_all(business_id, search=None):
        queryset = Supplier.objects.filter(business_id=business_id, is_active=True)
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(supplier_code__icontains=search) |
                Q(email__icontains=search) |
                Q(phone__icontains=search)
            )
        return queryset

    @staticmethod
    def get_by_id(supplier_id, business_id):
        return Supplier.objects.filter(
            id=supplier_id,
            business_id=business_id,
            is_active=True,
        ).first()

    @staticmethod
    def create(data, business_id, user=None):
        return Supplier.objects.create(
            **data,
            business_id=business_id,
            created_by=user,
            is_active=True,
        )

    @staticmethod
    def update(supplier, data, user=None):
        for key, value in data.items():
            setattr(supplier, key, value)
        if user:
            supplier.updated_by = user
        supplier.save()
        return supplier

    @staticmethod
    def delete(supplier):
        supplier.is_active = False
        supplier.save(update_fields=["is_active"])