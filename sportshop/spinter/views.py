import razorpay
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from decimal import Decimal
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from .forms import SignUpForm, LoginForm
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import Product, Category, Wishlist, Order, OrderItem
from .cart import Cart
from .filters import ProductFilter
from django.db.models import Q

# --------------------------
# HOME & ABOUT
# --------------------------
def home(request):
    categories = Category.objects.all()
    return render(request, 'spinter/home.html', {'categories': categories})


def about(request):
    categories = Category.objects.all()
    return render(request, 'spinter/about.html', {'categories': categories})


# --------------------------
# USER AUTHENTICATION
# --------------------------
def signup_view(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, 'Your account has been created successfully! Please log in.')
            return redirect('spinter:login')
    else:
        form = SignUpForm()
    return render(request, 'spinter/signup.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {username}!')
                return redirect('spinter:product_list')
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()
    return render(request, 'spinter/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('spinter:login')


# --------------------------
# CART MANAGEMENT
# --------------------------
def cart_add(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    cart.add(product=product)
    messages.success(request, f"Added {product.title} to cart.")
    return redirect('spinter:cart_detail')


def cart_remove(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    cart.remove(product)
    messages.info(request, f"Removed {product.title} from cart.")
    return redirect('spinter:cart_detail')


def cart_clear(request):
    cart = Cart(request)
    cart.clear()
    messages.warning(request, "Your cart has been cleared.")
    return redirect("spinter:cart_detail")


def cart_detail(request):
    cart = Cart(request)
    categories = Category.objects.all()
    return render(request, 'spinter/cart_detail.html', {
        'cart': cart,
        'categories': categories,
    })


def update_cart_quantity(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    action = request.POST.get('action')

    if action == 'increase':
        cart.add(product=product, quantity=1)   # ✅ removed update_quantity
    elif action == 'decrease':
        cart.add(product=product, quantity=-1)  # ✅ removed update_quantity

        # Optional: if quantity becomes 0, remove product from cart
        product_id_str = str(product.id)
        if product_id_str in cart.cart and cart.cart[product_id_str]['quantity'] <= 0:
            cart.remove(product)

    return redirect('spinter:cart_detail')

# --------------------------
# CHECKOUT & ORDER
# --------------------------
def checkout(request):
    cart = Cart(request)
    total_price = cart.get_total_price()

    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        address = request.POST.get('address')

        # Razorpay expects integer paisa amount
        amount = int(float(total_price) * 100)

        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        payment = client.order.create({
            'amount': amount,
            'currency': 'INR',
            'payment_capture': '1'
        })

        return render(request, 'spinter/payment_page.html', {
            'payment': payment,
            'total_price': total_price,
            'razorpay_key': settings.RAZORPAY_KEY_ID,
            'name': name,
            'email': email,
            'phone': phone,
            'address': address
        })

    return render(request, 'spinter/checkout.html', {'cart': cart})

def order_success(request):
    """Handle successful payment page"""
    return render(request, 'spinter/order_success.html')


# --------------------------
# WISHLIST
# --------------------------
def wishlist_view(request):
    wishlist = request.session.get('wishlist', [])
    wishlist_items = Product.objects.filter(id__in=wishlist)
    return render(request, 'spinter/wishlist.html', {'wishlist_items': wishlist_items})

def add_wishlist(request, product_id):
    wishlist = request.session.get('wishlist', [])
    if product_id not in wishlist:
        wishlist.append(product_id)
        request.session['wishlist'] = wishlist
    return redirect('spinter:wishlist')

def remove_wishlist(request, product_id):
    wishlist = request.session.get('wishlist', [])
    if product_id in wishlist:
        wishlist.remove(product_id)
        request.session['wishlist'] = wishlist
    return redirect('spinter:wishlist')


# --------------------------
#  SEARCH
# --------------------------
def product_list(request):
    query = request.GET.get('q', '').strip()
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')

    products = Product.objects.all()

    # 🔍 Filter by search text (use title field instead of name)
    if query:
        products = products.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(brand__icontains=query)
        )

    # 💰 Filter by price range
    if min_price:
        products = products.filter(price__gte=min_price)
    if max_price:
        products = products.filter(price__lte=max_price)

    context = {
        'products': products,
        'categories': Category.objects.all(),
        'cart_count': request.session.get('cart_count', 0),
        'wishlist_count': request.session.get('wishlist_count', 0),
        'search_q': query,
        'min_price': min_price,
        'max_price': max_price,
    }

    return render(request, 'spinter/product_list.html', context)


# ✅ Category-wise Products (with search + price filter)
def category_products(request, category_slug):
    category = get_object_or_404(Category, slug=category_slug)

    query = request.GET.get('q', '').strip()
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')

    products = Product.objects.filter(category=category)

    if query:
        products = products.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(brand__icontains=query)
        )

    if min_price:
        products = products.filter(price__gte=min_price)
    if max_price:
        products = products.filter(price__lte=max_price)

    context = {
        'category': category,
        'products': products,
        'categories': Category.objects.all(),
        'cart_count': request.session.get('cart_count', 0),
        'wishlist_count': request.session.get('wishlist_count', 0),
        'search_q': query,
        'min_price': min_price,
        'max_price': max_price,
    }
    return render(request, 'spinter/category_products.html', context)


# ✅ Dedicated Search Page (global search)
def search_results(request):
    query = request.GET.get('q', '').strip()
    results = []

    if query:
        results = Product.objects.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(brand__icontains=query)
        ).distinct()
    else:
        results = Product.objects.none()

    context = {
        'query': query,
        'results': results,
        'categories': Category.objects.all(),
        'cart_count': request.session.get('cart_count', 0),
        'wishlist_count': request.session.get('wishlist_count', 0),
    }
    return render(request, 'spinter/search_results.html', context)

def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug)
    categories = Category.objects.all()

    context = {
        'product': product,
        'categories': categories,
        'cart_count': request.session.get('cart_count', 0),
        'wishlist_count': request.session.get('wishlist_count', 0),
    }
    return render(request, 'spinter/product_detail.html', context)