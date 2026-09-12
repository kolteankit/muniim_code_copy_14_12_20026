from .repositories import CustomerRepository, SupplierRepository


class CustomerService:
    @staticmethod
    def get_all_customers(business_id, search=None):
        return CustomerRepository.get_all(business_id, search)

    @staticmethod
    def get_customer(customer_id, business_id):
        return CustomerRepository.get_by_id(customer_id, business_id)

    @staticmethod
    def create_customer(validated_data, business_id, user=None):
        return CustomerRepository.create(validated_data, business_id, user)

    @staticmethod
    def update_customer(customer, validated_data, user=None):
        return CustomerRepository.update(customer, validated_data, user)

    @staticmethod
    def delete_customer(customer):
        CustomerRepository.delete(customer)


class SupplierService:
    @staticmethod
    def get_all_suppliers(business_id, search=None):
        return SupplierRepository.get_all(business_id, search)

    @staticmethod
    def get_supplier(supplier_id, business_id):
        return SupplierRepository.get_by_id(supplier_id, business_id)

    @staticmethod
    def create_supplier(validated_data, business_id, user=None):
        return SupplierRepository.create(validated_data, business_id, user)

    @staticmethod
    def update_supplier(supplier, validated_data, user=None):
        return SupplierRepository.update(supplier, validated_data, user)

    @staticmethod
    def delete_supplier(supplier):
        SupplierRepository.delete(supplier)