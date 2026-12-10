"""Public institutional, legal, and SEO views for SutraKaksh."""
from __future__ import annotations

from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse

from apps.curriculum.models import AnalyseQuestion, Course, Problem


def schools_page(request):
    """Dedicated institutional overview and demo booking page for school principals & coordinators."""
    course_count = Course.objects.filter(is_published=True).count()
    question_count = AnalyseQuestion.objects.count() + Problem.objects.count()
    return render(
        request,
        "schools/for_schools.html",
        {
            "course_count": course_count,
            "question_count": question_count,
        },
    )


def privacy_page(request):
    """Public Privacy Policy & Student Data Protection commitments."""
    return render(request, "legal/privacy.html")


def terms_page(request):
    """Public Terms of Service for schools, teachers, and students."""
    return render(request, "legal/terms.html")


def robots_txt(request):
    """Serve robots.txt pointing search engines to public pages and dynamic sitemap."""
    sitemap_url = request.build_absolute_uri(reverse("sitemap_xml"))
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        "Disallow: /teacher/\n"
        "Disallow: /labs/\n"
        "Disallow: /tests/\n"
        f"Sitemap: {sitemap_url}\n"
    )
    return HttpResponse(body, content_type="text/plain")


def sitemap_xml(request):
    """Dynamic XML sitemap covering public marketing, class SEO, legal, and course pages."""
    paths = [
        reverse("home"),
        reverse("schools_page"),
        reverse("explore_courses"),
        reverse("privacy_page"),
        reverse("terms_page"),
    ]
    for grade in range(6, 13):
        paths.append(reverse(f"cbse_class_{grade}"))
    for slug in Course.objects.filter(is_published=True).order_by("grade", "order").values_list("slug", flat=True):
        paths.append(reverse("explore_course_detail", args=[slug]))

    url_nodes = "".join(
        f"<url><loc>{escape(request.build_absolute_uri(path))}</loc></url>"
        for path in paths
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{url_nodes}"
        "</urlset>\n"
    )
    return HttpResponse(xml, content_type="application/xml")
