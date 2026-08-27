from .models import Customer, Supplier
from django.db.models import Q


class CustomerRepository:

    @staticmethod
    def get_all(user,search=None):
        queryset = Customer.objects.filter(is_active=True,created_by=user)

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(customer_code__icontains=search) |
                Q(email__icontains=search) |
                Q(phone__icontains=search)
            )

        return queryset

    @staticmethod
    def get_by_id(user,customer_id):
        return Customer.objects.filter(
            id=customer_id,
            is_active=True,
            created_by=user
        ).first()

    @staticmethod
    def create(data,user):
        return Customer.objects.create(**data,created_by=user)


    @staticmethod
    def update(customer, data  ):
        for key, value in data.items():
            setattr(customer, key, value)

        customer.save()
        return customer

    @staticmethod
    def delete(customer):
        customer.is_active = False
        customer.save(update_fields=["is_active"] )


class SupplierRepository:

    @staticmethod
    def get_all(user, search=None):
        queryset = Supplier.objects.filter(
            is_active=True,
            created_by=user
        )

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(supplier_code__icontains=search) |
                Q(email__icontains=search) |
                Q(phone__icontains=search)
            )

        return queryset

    @staticmethod
    def get_by_id(supplier_id, user):
        return Supplier.objects.filter(
            id=supplier_id,
            is_active=True,
            created_by=user
        ).first()

    @staticmethod
    def create(data, user):
        return Supplier.objects.create(
            **data,
            created_by=user
        )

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