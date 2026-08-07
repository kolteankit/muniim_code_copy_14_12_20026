from .repositories import CustomerRepository, SupplierRepository
from django.db.models.deletion import ProtectedError


class CustomerService:

    @staticmethod
    def get_all_customers(search=None):
        return CustomerRepository.get_all(search)

    @staticmethod
    def get_customer(customer_id):
        return CustomerRepository.get_by_id(customer_id)

    @staticmethod
    def create_customer(validated_data):
        return CustomerRepository.create(validated_data)

    @staticmethod
    def update_customer(customer, validated_data):
        return CustomerRepository.update(customer, validated_data)

    @staticmethod
    def delete_customer(customer):
        CustomerRepository.delete(customer)


class SupplierService:

    @staticmethod
    def get_all_suppliers(search=None):
        return SupplierRepository.get_all(search)

    @staticmethod
    def get_supplier(supplier_id):
        return SupplierRepository.get_by_id(supplier_id)

    @staticmethod
    def create_supplier(validated_data):
        return SupplierRepository.create(validated_data)

    @staticmethod
    def update_supplier(supplier, validated_data):
        return SupplierRepository.update(supplier, validated_data)

    @staticmethod
    def delete_supplier(supplier):
        SupplierRepository.delete(supplier)