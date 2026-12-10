from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post


User = get_user_model()
POSTS_PER_PAGE = 10


def annotate_comment_count(queryset):
    return queryset.annotate(
        comment_count=Count('comments')
    )


def get_published_posts():
    posts = Post.objects.filter(
        pub_date__lte=timezone.now(),
        is_published=True,
        category__is_published=True,
    ).select_related(
        'category',
        'location',
        'author',
    ).prefetch_related(
        'comments',
    ).order_by(
        '-pub_date',
    )

    return annotate_comment_count(posts)


def paginate_queryset(request, queryset):
    paginator = Paginator(queryset, POSTS_PER_PAGE)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    page_obj = paginate_queryset(
        request,
        get_published_posts(),
    )

    return render(
        request,
        'blog/index.html',
        {
            'page_obj': page_obj,
            'post_list': page_obj,
        },
    )


def post_detail(request, post_id):
    posts = Post.objects.select_related(
        'category',
        'location',
        'author',
    ).prefetch_related(
        'comments',
    )

    post = get_object_or_404(
        annotate_comment_count(posts),
        id=post_id,
    )

    if post.author != request.user:
        if (
            not post.is_published
            or post.pub_date > timezone.now()
            or post.category is None
            or not post.category.is_published
        ):
            raise Http404

    comments = post.comments.select_related('author').all()

    return render(
        request,
        'blog/detail.html',
        {
            'post': post,
            'comments': comments,
            'form': CommentForm(),
        },
    )


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )

    page_obj = paginate_queryset(
        request,
        get_published_posts().filter(category=category),
    )

    return render(
        request,
        'blog/category.html',
        {
            'category': category,
            'page_obj': page_obj,
            'post_list': page_obj,
        },
    )


def profile(request, username):
    profile_user = get_object_or_404(
        User,
        username=username,
    )

    posts = Post.objects.filter(
        author=profile_user,
    ).select_related(
        'category',
        'location',
        'author',
    ).prefetch_related(
        'comments',
    ).order_by(
        '-pub_date',
    )

    if request.user != profile_user:
        posts = posts.filter(
            pub_date__lte=timezone.now(),
            is_published=True,
            category__is_published=True,
        )

    posts = annotate_comment_count(posts)
    page_obj = paginate_queryset(request, posts)

    return render(
        request,
        'blog/profile.html',
        {
            'profile': profile_user,
            'page_obj': page_obj,
            'post_list': page_obj,
        },
    )


@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = ProfileForm(
            request.POST,
            instance=request.user,
        )

        if form.is_valid():
            form.save()
            return redirect(
                'blog:profile',
                username=request.user.username,
            )
    else:
        form = ProfileForm(instance=request.user)

    return render(
        request,
        'blog/user.html',
        {'form': form},
    )


@login_required
def post_create(request):
    if request.method == 'POST':
        form = PostForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()

            return redirect(
                'blog:profile',
                username=request.user.username,
            )
    else:
        form = PostForm()

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def post_edit(request, post_id):
    post = get_object_or_404(
        Post,
        id=post_id,
    )

    if post.author != request.user:
        return redirect(
            'blog:post_detail',
            post_id=post_id,
        )

    if request.method == 'POST':
        form = PostForm(
            request.POST,
            request.FILES,
            instance=post,
        )

        if form.is_valid():
            form.save()
            return redirect(
                'blog:post_detail',
                post_id=post_id,
            )
    else:
        form = PostForm(instance=post)

    return render(
        request,
        'blog/create.html',
        {
            'form': form,
            'post': post,
        },
    )


@login_required
def post_delete(request, post_id):
    post = get_object_or_404(
        Post,
        id=post_id,
    )

    if post.author != request.user:
        return redirect(
            'blog:post_detail',
            post_id=post_id,
        )

    if request.method == 'POST':
        post.delete()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(
        request,
        'blog/create.html',
        {
            'post': post,
            'form': PostForm(instance=post),
            'is_delete': True,
        },
    )


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(
        get_published_posts(),
        id=post_id,
    )

    if request.method == 'POST':
        form = CommentForm(request.POST)

        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()

    return redirect(
        'blog:post_detail',
        post_id=post_id,
    )


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        id=comment_id,
        post_id=post_id,
    )

    if comment.author != request.user:
        return redirect(
            'blog:post_detail',
            post_id=post_id,
        )

    if request.method == 'POST':
        form = CommentForm(
            request.POST,
            instance=comment,
        )

        if form.is_valid():
            form.save()
            return redirect(
                'blog:post_detail',
                post_id=post_id,
            )
    else:
        form = CommentForm(instance=comment)

    return render(
        request,
        'blog/comment.html',
        {
            'form': form,
            'comment': comment,
            'post': comment.post,
        },
    )


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        id=comment_id,
        post_id=post_id,
    )

    if comment.author != request.user:
        return redirect(
            'blog:post_detail',
            post_id=post_id,
        )

    if request.method == 'POST':
        comment.delete()
        return redirect(
            'blog:post_detail',
            post_id=post_id,
        )

    return render(
        request,
        'blog/comment.html',
        {
            'comment': comment,
            'post': comment.post,
        },
    )
