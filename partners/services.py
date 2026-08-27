from .repositories import CustomerRepository, SupplierRepository


class CustomerService:

    @staticmethod
    def get_all_customers(user, search=None):
        return CustomerRepository.get_all(user, search)

    @staticmethod
    def get_customer(customer_id, user):
        return CustomerRepository.get_by_id(customer_id, user)

    @staticmethod
    def create_customer(validated_data,user):
        return CustomerRepository.create(validated_data, user)

    @staticmethod
    def update_customer(customer, validated_data):
        return CustomerRepository.update(customer, validated_data)

    @staticmethod
    def delete_customer(customer):
        CustomerRepository.delete(customer)


class SupplierService:

    @staticmethod
    def get_all_suppliers(user, search=None):
        return SupplierRepository.get_all(user, search)

    @staticmethod
    def get_supplier(supplier_id, user):
        return SupplierRepository.get_by_id(supplier_id, user)

    @staticmethod
    def create_supplier(validated_data, user):
        return SupplierRepository.create(validated_data, user)

    @staticmethod
    def update_supplier(supplier, validated_data):
        return SupplierRepository.update(supplier, validated_data)

    @staticmethod
    def delete_supplier(supplier):
        SupplierRepository.delete(supplier)