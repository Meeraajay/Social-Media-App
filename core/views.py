from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from .models import Post, Like, Comment
from django.contrib.auth.models import User
from django.contrib import messages
from django.http.response import StreamingHttpResponse, JsonResponse
from openai import OpenAI # This is correct for Groq using OpenAI client
from django.views.decorators.csrf import csrf_exempt
from dotenv import load_dotenv
import os
import json

# ====================================================================
# API KEY & AI SETUP
# ====================================================================

# Load environment variables from .env file
load_dotenv() 

# Configure Groq client using the OpenAI library
client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"), # Reads from your .env file
    base_url="https://api.groq.com/openai/v1"
)

# ====================================================================

def index(request):
    # This view is usually for your main landing page. 
    # If your AI chat is on 'ai.html', then this 'index' might not be used for AI.
    return render(request, 'index.html')

@login_required 
def ai(request):
    return render(request, "ai.html") # This should render your AI chat template


def generate_response(question):
    """Generates a streaming response from the Groq AI model."""
    try:
        stream = client.chat.completions.create(
            model="llama-3.1-8b-instant", # Or "llama3-70b-8192" or "mixtral-8x7b-32768"
            messages=[
                {"role": "system", "content": "You are a helpful AI assistant for a campus social media app. Provide concise and relevant information."},
                {"role": "user", "content": question}
            ],
            stream=True,
            temperature=0.7, 
            max_tokens=1024, 
        )

        for chunk in stream:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content

    except Exception as e:
        print(f"AI Error: {e}") 
        yield f"⚠️ AI Service Error: I encountered an issue. Please try again or check server logs. ({str(e)})"


@csrf_exempt 
def answer(request):
    """Handles streaming AI response for AJAX requests."""
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            message = data.get("message", "").strip()
            if not message: # Don't send empty messages to AI
                return JsonResponse({"error": "Message cannot be empty"}, status=400)
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)
        except Exception:
            return JsonResponse({"error": "Bad request format"}, status=400)

        # THIS IS THE CRITICAL FIX: Calls generate_response which talks to Groq
        return StreamingHttpResponse(
            generate_response(message),
            content_type="text/plain"
        )
    
    return JsonResponse({"error": "Method not allowed"}, status=405) 


# ====================================================================
# SOCIAL MEDIA APP VIEWS (Unchanged for clarity, but included)
# ====================================================================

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

# ====================================================================
# AUTHENTICATION VIEWS (Unchanged for clarity, but included)
# ====================================================================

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