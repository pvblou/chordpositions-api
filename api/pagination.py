from rest_framework.pagination import PageNumberPagination


class PaginacionEstandar(PageNumberPagination):
    """Paginación numérica con tamaño configurable por el cliente."""

    page_size = 12
    page_size_query_param = 'page_size'
    max_page_size = 100
