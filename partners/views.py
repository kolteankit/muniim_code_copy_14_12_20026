from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models.deletion import ProtectedError

from core.permissions import IsBusinessMember
from .serializers import CustomerSerializer, SupplierSerializer
from .services import CustomerService, SupplierService


# =========================
# Customer APIs
# =========================

class CustomerListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Partners / Customers"],
        responses=CustomerSerializer(many=True),
    )
    def get(self, request):
        search = request.query_params.get("search")

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))
            if page < 1 or page_size < 1:
                raise ValueError
        except ValueError:
            raise ValidationError({
                "message": "page and page_size must be positive integers."
            })

        customers = CustomerService.get_all_customers(request.business_id, search)
        paginator = Paginator(customers, page_size)
        page_obj = paginator.get_page(page)
        serializer = CustomerSerializer(page_obj.object_list, many=True, context={"request": request})

        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_obj.number,
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None,
            "results": serializer.data
        })

    @extend_schema(
        tags=["Partners / Customers"],
        request=CustomerSerializer,
        responses={201: CustomerSerializer}
    )
    def post(self, request):
        serializer = CustomerSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            customer = CustomerService.create_customer(
                serializer.validated_data,
                request.business_id,
                request.user
            )
            return Response(
                CustomerSerializer(customer, context={"request": request}).data,
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CustomerDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Partners / Customers"],
        responses=CustomerSerializer,
    )
    def get(self, request, pk):
        customer = CustomerService.get_customer(pk, request.business_id)
        if not customer:
            return Response(
                {"message": "Customer not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = CustomerSerializer(customer, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        tags=["Partners / Customers"],
        request=CustomerSerializer,
        responses=CustomerSerializer,
    )
    def put(self, request, pk):
        customer = CustomerService.get_customer(pk, request.business_id)
        if not customer:
            return Response(
                {"message": "Customer not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = CustomerSerializer(customer, data=request.data, context={"request": request})
        if serializer.is_valid():
            customer = CustomerService.update_customer(customer, serializer.validated_data, request.user)
            return Response(CustomerSerializer(customer, context={"request": request}).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Partners / Customers"],
        request=CustomerSerializer,
        responses=CustomerSerializer,
    )
    def patch(self, request, pk):
        customer = CustomerService.get_customer(pk, request.business_id)
        if not customer:
            return Response(
                {"message": "Customer not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = CustomerSerializer(customer, data=request.data, partial=True, context={"request": request})
        if serializer.is_valid():
            customer = CustomerService.update_customer(customer, serializer.validated_data, request.user)
            return Response(CustomerSerializer(customer, context={"request": request}).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Partners / Customers"],
        responses={204: None, 404: None}
    )
    def delete(self, request, pk):
        customer = CustomerService.get_customer(pk, request.business_id)
        if not customer:
            return Response(
                {"message": "Customer not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            CustomerService.delete_customer(customer)
            return Response(
                {"message": "Customer deleted successfully"},
                status=status.HTTP_200_OK,
            )
        except ProtectedError:
            return Response(
                {"error": "Customer cannot be deleted because it is associated with existing invoices."},
                status=status.HTTP_409_CONFLICT,
            )


# =========================
# Supplier APIs
# =========================

class SupplierListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Partners / Suppliers"],
        responses=SupplierSerializer(many=True),
    )
    def get(self, request):
        search = request.query_params.get("search")

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))
            if page < 1 or page_size < 1:
                raise ValueError
        except ValueError:
            raise ValidationError({
                "message": "page and page_size must be positive integers."
            })

        suppliers = SupplierService.get_all_suppliers(request.business_id, search)
        paginator = Paginator(suppliers, page_size)
        page_obj = paginator.get_page(page)
        serializer = SupplierSerializer(page_obj.object_list, many=True, context={"request": request})

        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_obj.number,
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None,
            "results": serializer.data
        })

    @extend_schema(
        tags=["Partners / Suppliers"],
        request=SupplierSerializer,
        responses={201: SupplierSerializer},
    )
    def post(self, request):
        serializer = SupplierSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            supplier = SupplierService.create_supplier(
                serializer.validated_data,
                request.business_id,
                request.user
            )
            return Response(
                SupplierSerializer(supplier, context={"request": request}).data,
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SupplierDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Partners / Suppliers"],
        responses=SupplierSerializer,
    )
    def get(self, request, pk):
        supplier = SupplierService.get_supplier(pk, request.business_id)
        if not supplier:
            return Response(
                {"message": "Supplier not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = SupplierSerializer(supplier, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        tags=["Partners / Suppliers"],
        request=SupplierSerializer,
        responses=SupplierSerializer,
    )
    def put(self, request, pk):
        supplier = SupplierService.get_supplier(pk, request.business_id)
        if not supplier:
            return Response(
                {"message": "Supplier not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = SupplierSerializer(supplier, data=request.data, context={"request": request})
        if serializer.is_valid():
            supplier = SupplierService.update_supplier(supplier, serializer.validated_data, request.user)
            return Response(SupplierSerializer(supplier, context={"request": request}).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Partners / Suppliers"],
        request=SupplierSerializer,
        responses=SupplierSerializer,
    )
    def patch(self, request, pk):
        supplier = SupplierService.get_supplier(pk, request.business_id)
        if not supplier:
            return Response(
                {"message": "Supplier not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = SupplierSerializer(supplier, data=request.data, partial=True, context={"request": request})
        if serializer.is_valid():
            supplier = SupplierService.update_supplier(supplier, serializer.validated_data, request.user)
            return Response(SupplierSerializer(supplier, context={"request": request}).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Partners / Suppliers"],
        responses={204: None, 404: None}
    )
    def delete(self, request, pk):
        supplier = SupplierService.get_supplier(pk, request.business_id)
        if not supplier:
            return Response(
                {"error": "Supplier not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            SupplierService.delete_supplier(supplier)
            return Response(
                {"message": "Supplier deleted successfully"},
                status=status.HTTP_200_OK,
            )
        except ProtectedError:
            return Response(
                {"error": "Supplier cannot be deleted because it is associated with existing purchases."},
                status=status.HTTP_409_CONFLICT,
            )
