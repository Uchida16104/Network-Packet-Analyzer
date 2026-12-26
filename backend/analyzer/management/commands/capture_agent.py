import time
import logging
from django.core.management.base import BaseCommand
from scapy.all import sniff
from analyzer.models import CaptureState, PacketRecord
from analyzer.capture import packet_to_record

logger = logging.getLogger("capture_agent")


class Command(BaseCommand):
    help = "Run the persistent Scapy packet-capture agent."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Capture agent started."))
        last_signature = None
        saved_since_cleanup = 0

        while True:
            try:
                state = CaptureState.singleton()
                if state.status != "running" or not state.interface:
                    last_signature = None
                    time.sleep(1)
                    continue

                signature = (state.interface, state.updated_at.isoformat())
                interface = state.interface

                # A changed interface or start request creates a new capture session.
                if signature != last_signature:
                    self.stdout.write(f"Capturing on {interface}")
                    last_signature = signature

                def save_packet(packet):
                    nonlocal saved_since_cleanup
                    record = packet_to_record(packet, interface)
                    record.save()
                    saved_since_cleanup += 1
                    if saved_since_cleanup >= 100:
                        # Keep the newest 5,000 records to bound disk usage.
                        old_ids = list(
                            PacketRecord.objects.order_by("-timestamp")
                            .values_list("id", flat=True)[5000:]
                        )
                        if old_ids:
                            PacketRecord.objects.filter(id__in=old_ids).delete()
                        saved_since_cleanup = 0

                # A short timeout lets the agent re-check the stop/interface state.
                sniff(
                    iface=interface,
                    prn=save_packet,
                    store=False,
                    timeout=1,
                )
            except KeyboardInterrupt:
                self.stdout.write("Capture agent stopped.")
                break
            except Exception as exc:
                logger.exception("Capture loop error: %s", exc)
                time.sleep(2)
