import django_filters
from .models import Product

class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr='lte')
    q = django_filters.CharFilter(field_name="name", lookup_expr='icontains', label='Search')

    class Meta:
        model = Product
        fields = ['q', 'min_price', 'max_price']
