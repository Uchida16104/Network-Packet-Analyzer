from datetime import datetime, timezone as dt_timezone
from scapy.all import IP, IPv6, TCP, UDP, ICMP, ARP, DNS, DNSQR, Ether
from .models import PacketRecord

def _safe_value(value):
    """Convert Scapy values into JSON-safe strings without storing payload bytes."""
    if value is None:
        return None
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")[:160]
    return str(value)[:160]


def packet_to_record(packet, interface):
    """Extract protocol headers and metadata only; never persist raw packet bytes."""
    src = ""
    dst = ""
    protocol = "OTHER"
    src_port = None
    dst_port = None
    details = {}
    layers = []

    try:
        layers = [layer.__name__ for layer in packet.layers()]
        if Ether in packet:
            details["ethernet"] = {
                "src": _safe_value(packet[Ether].src),
                "dst": _safe_value(packet[Ether].dst),
                "type": _safe_value(packet[Ether].type),
            }

        if IP in packet:
            ip = packet[IP]
            src, dst = ip.src, ip.dst
            protocol = "IPv4"
            details["ip"] = {
                "version": ip.version, "ihl": ip.ihl, "ttl": ip.ttl,
                "id": ip.id, "flags": _safe_value(ip.flags),
                "fragment_offset": ip.frag, "protocol_number": ip.proto,
            }
        elif IPv6 in packet:
            ip = packet[IPv6]
            src, dst = ip.src, ip.dst
            protocol = "IPv6"
            details["ipv6"] = {
                "version": ip.version, "traffic_class": ip.tc,
                "flow_label": ip.fl, "hop_limit": ip.hlim,
                "next_header": ip.nh,
            }
        elif ARP in packet:
            arp = packet[ARP]
            src, dst = arp.psrc, arp.pdst
            protocol = "ARP"
            details["arp"] = {
                "operation": arp.op, "sender_mac": arp.hwsrc,
                "target_mac": arp.hwdst,
            }

        if TCP in packet:
            tcp = packet[TCP]
            protocol = "TCP"
            src_port, dst_port = int(tcp.sport), int(tcp.dport)
            details["tcp"] = {
                "source_port": src_port, "destination_port": dst_port,
                "sequence": int(tcp.seq), "acknowledgment": int(tcp.ack),
                "flags": _safe_value(tcp.flags), "window": int(tcp.window),
                "data_offset": tcp.dataofs,
            }
        elif UDP in packet:
            udp = packet[UDP]
            protocol = "UDP"
            src_port, dst_port = int(udp.sport), int(udp.dport)
            details["udp"] = {
                "source_port": src_port, "destination_port": dst_port,
                "length": int(udp.len or 0),
            }
        elif ICMP in packet:
            icmp = packet[ICMP]
            protocol = "ICMP"
            details["icmp"] = {
                "type": int(icmp.type), "code": int(icmp.code),
                "identifier": int(icmp.id), "sequence": int(icmp.seq),
            }

        if DNS in packet:
            dns = packet[DNS]
            protocol = "DNS"
            details["dns"] = {
                "id": int(dns.id), "is_response": bool(dns.qr),
                "opcode": int(dns.opcode), "response_code": int(dns.rcode),
                "question_count": int(dns.qdcount),
                "answer_count": int(dns.ancount),
            }
            if DNSQR in packet:
                details["dns"]["query_name"] = _safe_value(
                    packet[DNSQR].qname
                )

        summary = packet.summary()[:500]
        timestamp = datetime.fromtimestamp(
            float(packet.time), tz=dt_timezone.utc
        )
        return PacketRecord(
            timestamp=timestamp, interface=interface or "",
            src=src, dst=dst, protocol=protocol,
            length=len(packet), src_port=src_port, dst_port=dst_port,
            summary=summary, layers=layers, details=details,
        )
    except Exception as exc:
        # Malformed or unsupported packets are still represented safely.
        return PacketRecord(
            timestamp=datetime.now(dt_timezone.utc),
            interface=interface or "", src=src, dst=dst,
            protocol="OTHER", length=len(packet),
            summary=f"Packet parsing error: {type(exc).__name__}",
            layers=layers, details={},
        )
