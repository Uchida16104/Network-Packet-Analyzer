import csv
import io
from datetime import timedelta
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.db.models import Count, Sum
from scapy.all import get_if_list, get_if_addr
from .models import CaptureState, PacketRecord
from django.conf import settings


def _allowed_interfaces():
    detected = get_if_list()
    configured = settings.CAPTURE_INTERFACES
    if configured:
        return [name for name in detected if name in configured]
    return detected


@require_GET
def health(request):
    return JsonResponse({"ok": True, "service": "network-packet-analyzer"})


@require_GET
def status(request):
    state = CaptureState.singleton()
    return JsonResponse({
        "capture_status": state.status,
        "interface": state.interface,
        "updated_at": state.updated_at.isoformat(),
        "packet_count": PacketRecord.objects.count(),
        "server_time": timezone.now().isoformat(),
    })


@require_GET
def interfaces(request):
    result = []
    allowed = set(_allowed_interfaces())
    for name in sorted(allowed):
        try:
            address = get_if_addr(name)
        except Exception:
            address = ""
        result.append({"name": name, "ipv4": address})
    return JsonResponse({"interfaces": result})


@require_POST
def start_capture(request):
    import json
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    if data.get("authorized") is not True:
        return JsonResponse({
            "error": "Explicit authorization confirmation is required."
        }, status=400)

    interface = str(data.get("interface", "")).strip()
    if interface not in _allowed_interfaces():
        return JsonResponse({"error": "Interface is not allowed."}, status=400)

    state = CaptureState.singleton()
    state.status = "running"
    state.interface = interface
    state.save(update_fields=["status", "interface", "updated_at"])
    return JsonResponse({
        "ok": True, "capture_status": state.status,
        "interface": state.interface,
        "message": "Capture requested. Ensure the capture agent is running."
    })


@require_POST
def stop_capture(request):
    state = CaptureState.singleton()
    state.status = "stopped"
    state.save(update_fields=["status", "updated_at"])
    return JsonResponse({"ok": True, "capture_status": "stopped"})


@require_GET
def packets(request):
    try:
        limit = max(1, min(int(request.GET.get("limit", "100")), 500))
    except ValueError:
        limit = 100

    qs = PacketRecord.objects.all()
    protocol = request.GET.get("protocol", "").strip().upper()
    search = request.GET.get("q", "").strip()[:100]

    if protocol and protocol != "ALL":
        qs = qs.filter(protocol=protocol)
    if search:
        from django.db.models import Q
        qs = qs.filter(
            Q(src__icontains=search) | Q(dst__icontains=search) |
            Q(summary__icontains=search) |
            Q(src_port__icontains=search) | Q(dst_port__icontains=search)
        )

    rows = [{
        "id": p.id, "timestamp": p.timestamp.isoformat(),
        "interface": p.interface, "src": p.src, "dst": p.dst,
        "protocol": p.protocol, "length": p.length,
        "src_port": p.src_port, "dst_port": p.dst_port,
        "summary": p.summary, "layers": p.layers,
        "details": p.details,
    } for p in qs[:limit]]
    return JsonResponse({"packets": rows, "count": len(rows)})


@require_GET
def stats(request):
    since = timezone.now() - timedelta(seconds=60)
    qs = PacketRecord.objects.filter(timestamp__gte=since)
    total = qs.count()
    bytes_total = qs.aggregate(total=Sum("length"))["total"] or 0
    protocols = list(
        qs.values("protocol").annotate(count=Count("id"))
        .order_by("-count")[:12]
    )
    top_sources = list(
        qs.exclude(src="").values("src")
        .annotate(count=Count("id")).order_by("-count")[:8]
    )
    top_destinations = list(
        qs.exclude(dst="").values("dst")
        .annotate(count=Count("id")).order_by("-count")[:8]
    )
    return JsonResponse({
        "window_seconds": 60,
        "packets_last_60s": total,
        "bytes_last_60s": bytes_total,
        "average_bytes_per_second": round(bytes_total / 60, 2),
        "protocols": protocols,
        "top_sources": top_sources,
        "top_destinations": top_destinations,
    })


@require_GET
def export_csv(request):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "timestamp", "interface", "source", "destination",
        "protocol", "source_port", "destination_port", "length", "summary"
    ])
    for p in PacketRecord.objects.all()[:10000]:
        writer.writerow([
            p.timestamp.isoformat(), p.interface, p.src, p.dst,
            p.protocol, p.src_port or "", p.dst_port or "",
            p.length, p.summary
        ])
    response = HttpResponse(output.getvalue(), content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="packets.csv"'
    return response


@require_GET
def ui_status(request):
    state = CaptureState.singleton()
    color = "#22c55e" if state.status == "running" else "#94a3b8"
    html = (
        '<span style="display:inline-flex;align-items:center;gap:8px">'
        f'<span style="width:8px;height:8px;border-radius:50%;background:{color}"></span>'
        f'<span>{state.status.upper()}</span></span>'
    )
    return HttpResponse(html, content_type="text/html; charset=utf-8")
