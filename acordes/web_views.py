from django.shortcuts import render


def dashboard(request):
    """Dashboard web que consume la API con JWT."""
    return render(request, 'acordes/dashboard.html')
