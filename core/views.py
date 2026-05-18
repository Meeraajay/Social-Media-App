from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from .models import Post, Like, Comment
from django.contrib.auth.models import User
from django.contrib import messages
from django.http.response import StreamingHttpResponse, JsonResponse
from openai import OpenAI
from django.views.decorators.csrf import csrf_exempt
from dotenv import load_dotenv
import os
import json

load_dotenv()

# ✅ GROQ SETUP (safe for GitHub)
client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)

def index(request):
    return render(request, 'index.html')

def generate_response(question):
    try:
        # ✅ Using Groq's fast & free model
        stream = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": question}],
            stream=True
        )
        for chunk in stream:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content
    except Exception as e:
        # Graceful fallback so your app doesn't crash
        yield f"⚠️ AI Service Error: {str(e)}"

        
@csrf_exempt
def answer(request):
    """Handles streaming AI response"""
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            message = data.get("message", "")
        except:
            message = ""

        def stream():
            # Replace this with your actual AI streaming logic
            response = f"AI Response to: {message}"
            for word in response.split():
                yield word + " "

        return StreamingHttpResponse(stream(), content_type="text/plain")

    return StreamingHttpResponse("Invalid request", status=400)

@login_required
def feed(request):
    posts = Post.objects.all().order_by('-created_at')
    return render(request, 'feed.html', {'posts': posts})

@login_required
def create_post(request):
    if request.method == "POST":
        content = request.POST['content']
        image = request.FILES.get('image')

        Post.objects.create(
            user=request.user,
            content=content,
            image=image
        )
        return redirect('feed')

    return render(request, 'create_post.html')

# --- LIKE FUNCTIONALITY ---
@login_required
def like_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    like = Like.objects.filter(user=request.user, post=post).first()
    
    if like:
        like.delete()
        liked = False
    else:
        Like.objects.create(user=request.user, post=post)
        liked = True
    
    return JsonResponse({
        'liked': liked,
        'total_likes': post.likes.count()
    })

# --- COMMENT FUNCTIONALITY ---
@login_required
def add_comment(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    
    if request.method == "POST":
        content = request.POST.get('content', '').strip()
        
        if content:
            comment = Comment.objects.create(
                user=request.user,
                post=post,
                content=content
            )
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'comment_id': comment.id,
                    'username': comment.user.username,
                    'content': comment.content,
                    'created_at': comment.created_at.strftime('%Y-%m-%d %H:%M')
                })
        
        return redirect('feed')
    
    return redirect('feed')

@login_required
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment, id=comment_id)
    
    if request.user == comment.user or request.user == comment.post.user:
        comment.delete()
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        
        return redirect('feed')
    
    return redirect('feed')

def login_view(request):
    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect('feed')
        else:
            return render(request, 'login.html', {'error': 'Invalid credentials'})

    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    return redirect('login')

def register_view(request):
    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['password']
        confirm = request.POST['confirm']

        if password != confirm:
            return render(request, 'register.html', {'error': 'Passwords do not match'})

        if User.objects.filter(username=username).exists():
            return render(request, 'register.html', {'error': 'Username already exists'})

        user = User.objects.create_user(
            username=username,
            password=password,
            email=request.POST.get('email')
        )
        
        messages.success(request, "Account created successfully")
        return redirect('login')

    return render(request, 'register.html')

@login_required
def profile_view(request):
    user = request.user
    user_posts = Post.objects.filter(user=user)
    return render(request, 'profile.html', {
        'user': user,
        'user_posts': user_posts,
        'post_count': user_posts.count()
    })


@login_required
def ai(request):
    return render(request, "ai.html")   # change this if your template has a different name