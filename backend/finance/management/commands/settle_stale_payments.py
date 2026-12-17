from django.core.management.base import BaseCommand

from finance import services


class Command(BaseCommand):
    help = 'Ask the provider about payments still pending after N hours (applying late successes), then mark the rest abandoned.'

    def add_arguments(self, parser):
        parser.add_argument('--hours', type=int, default=24)

    def handle(self, *args, **opts):
        self.stdout.write(f'Marked abandoned: {services.settle_stale_payments(opts["hours"])}')
