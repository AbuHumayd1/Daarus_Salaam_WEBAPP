from datetime import date, timedelta

from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import Programme
from accounts.models import User
from accounts.permissions import HasPerm
from accounts.views import AdminPagination, PublicView

from . import services
from .models import Adjustment, FeeItem, FinanceAuditLog, Invoice, Payment


def money(minor, currency):
    return {'amount_minor': minor, 'currency': currency}


def payment_payload(p):
    return {'reference': p.reference, 'provider': p.provider, 'method': p.method, 'status': p.status, 'amount_minor': p.amount_minor,
            'currency': p.currency, 'paid_at': p.paid_at, 'receipt_number': p.receipt_number, 'invoice': p.invoice.number,
            'sponsor_name': p.sponsor_name, 'created_at': p.created_at}


def invoice_payload(i, detail=False):
    data = {'number': i.number, 'kind': i.kind, 'status': i.status, 'currency': i.currency, 'subtotal_minor': i.subtotal_minor,
            'discount_minor': i.discount_minor, 'total_minor': i.total_minor, 'paid_minor': i.paid_minor, 'refunded_minor': i.refunded_minor,
            'outstanding_minor': i.outstanding_minor, 'due_date': i.due_date, 'created_at': i.created_at,
            'application': i.application.reference if i.application_id else None}
    if detail:
        data['lines'] = [{'description': l.description, 'amount_minor': l.amount_minor} for l in i.lines.all()]
        data['adjustments'] = [{'kind': a.kind, 'amount_minor': a.amount_minor, 'reason': a.reason} for a in i.adjustments.all()]
        data['payments'] = [payment_payload(p) for p in i.payments.all()]
    return data


def invoices_qs():
    return Invoice.objects.select_related('application', 'user').prefetch_related('lines', 'adjustments', 'payments__invoice')


# ---- Payer side ------------------------------------------------------------------------------

class MyInvoicesView(APIView):
    def get(self, request):
        return Response([invoice_payload(i) for i in invoices_qs().filter(user=request.user)])


class MyInvoiceDetailView(APIView):
    def get(self, request, number):
        return Response(invoice_payload(get_object_or_404(invoices_qs(), number=number, user=request.user), detail=True))


class PayView(APIView):
    throttle_scope = 'payment_init'

    def post(self, request, number):
        invoice = get_object_or_404(Invoice, number=number, user=request.user)
        payment, url = services.start_payment(request.user, invoice)
        return Response({'reference': payment.reference, 'authorization_url': url}, status=status.HTTP_201_CREATED)


class MyPaymentVerifyView(APIView):
    """Asks the provider; the response body of this call is only a status report, never the source of truth."""
    def post(self, request, reference):
        get_object_or_404(Payment, reference=reference, invoice__user=request.user)
        payment = services.verify_and_apply(reference)
        return Response(payment_payload(Payment.objects.select_related('invoice').get(pk=payment.pk)))


class MyPaymentsView(APIView):
    def get(self, request):
        return Response([payment_payload(p) for p in Payment.objects.select_related('invoice').filter(invoice__user=request.user)])


def receipt_payload(p):
    return {'receipt_number': p.receipt_number, 'reference': p.reference, 'paid_at': p.paid_at, 'amount_minor': p.amount_minor,
            'currency': p.currency, 'method': p.method or p.provider, 'invoice': p.invoice.number, 'payer': p.invoice.user.full_name,
            'sponsor_name': p.sponsor_name, 'refunded_minor': sum(r.amount_minor for r in p.refunds.all())}


class MyReceiptView(APIView):
    def get(self, request, reference):
        p = get_object_or_404(Payment.objects.select_related('invoice__user'), reference=reference, invoice__user=request.user, status=Payment.SUCCESS)
        return Response(receipt_payload(p))


class PaystackWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = 'webhook'

    def post(self, request):
        raw = request._request.body
        code, outcome = services.handle_webhook(raw, request.headers.get('x-paystack-signature', ''))
        return Response({'outcome': outcome}, status=code)


class PublicFeesView(PublicView):
    def get(self, request):
        items = FeeItem.objects.filter(is_active=True, is_public=True, programme__status=Programme.PUBLISHED).select_related('programme')
        return Response([{'programme': f.programme.slug, 'name': f.name, 'fee_type': f.fee_type, 'billing_period': f.billing_period,
                          **money(f.amount_minor, f.currency)} for f in items])


# ---- Staff -----------------------------------------------------------------------------------

class FeeItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeItem
        fields = '__all__'
        extra_kwargs = {'amount_minor': {'min_value': 1, 'max_value': 10**12}}

    def validate_currency(self, value):
        return value.upper()


class FeeItemListView(APIView):
    def get_permissions(self):
        return [HasPerm('finance.view' if self.request.method == 'GET' else 'finance.manage_fees')()]

    def get(self, request):
        qs = FeeItem.objects.all()
        if request.query_params.get('programme'):
            qs = qs.filter(programme__slug=request.query_params['programme'])
        return Response(FeeItemSerializer(qs, many=True).data)

    def post(self, request):
        s = FeeItemSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        item = s.save()
        services.audit('fee_created', request.user, 'fee_item', item.pk, amount=item.amount_minor)
        return Response(FeeItemSerializer(item).data, status=status.HTTP_201_CREATED)


class FeeItemDetailView(APIView):
    permission_classes = [HasPerm('finance.manage_fees')]

    def patch(self, request, pk):
        item = get_object_or_404(FeeItem, pk=pk)
        before = item.amount_minor
        s = FeeItemSerializer(item, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        item = s.save()   # existing invoices keep their own line amounts: fee changes never rewrite history
        services.audit('fee_updated', request.user, 'fee_item', item.pk, before=before, after=item.amount_minor)
        return Response(FeeItemSerializer(item).data)


class StaffInvoiceListView(APIView):
    permission_classes = [HasPerm('finance.view')]

    def get(self, request):
        qs = invoices_qs().order_by('-created_at')
        p = request.query_params
        if p.get('status'):
            qs = qs.filter(status=p['status'])
        if p.get('user'):
            qs = qs.filter(user_id=p['user'])
        pager = AdminPagination()
        return pager.get_paginated_response([invoice_payload(i) for i in pager.paginate_queryset(qs, request)])


class LineSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=200)
    amount_minor = serializers.IntegerField(min_value=1, max_value=10**12)


class IssueSerializer(serializers.Serializer):
    user = serializers.IntegerField()
    lines = LineSerializer(many=True, allow_empty=False, max_length=20)
    currency = serializers.RegexField(r'^[A-Za-z]{3}$', required=False)
    due_date = serializers.DateField(required=False, allow_null=True)


class StaffInvoiceIssueView(APIView):
    permission_classes = [HasPerm('finance.issue_invoice')]

    def post(self, request):
        s = IssueSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        user = get_object_or_404(User, pk=d['user'])
        invoice = services.issue_invoice(request.user, user, d['lines'], (d.get('currency') or '').upper() or None, d.get('due_date'))
        return Response(invoice_payload(invoices_qs().get(pk=invoice.pk), True), status=status.HTTP_201_CREATED)


class StaffInvoiceDetailView(APIView):
    permission_classes = [HasPerm('finance.view')]

    def get(self, request, number):
        return Response(invoice_payload(get_object_or_404(invoices_qs(), number=number), True))


class VoidSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300)


class StaffInvoiceVoidView(APIView):
    permission_classes = [HasPerm('finance.issue_invoice')]

    def post(self, request, number):
        s = VoidSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.void_invoice(request.user, get_object_or_404(Invoice, number=number), s.validated_data['reason'])
        return Response(invoice_payload(invoices_qs().get(number=number), True))


class AdjustmentSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=[Adjustment.SCHOLARSHIP, Adjustment.DISCOUNT])
    amount_minor = serializers.IntegerField(min_value=1, max_value=10**12)
    reason = serializers.CharField(max_length=300)


class StaffAdjustmentView(APIView):
    permission_classes = [HasPerm('finance.discount_approve')]

    def post(self, request, number):
        s = AdjustmentSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.add_adjustment(request.user, get_object_or_404(Invoice, number=number), **s.validated_data)
        return Response(invoice_payload(invoices_qs().get(number=number), True), status=status.HTTP_201_CREATED)


class ManualPaymentSerializer(serializers.Serializer):
    amount_minor = serializers.IntegerField(min_value=1, max_value=10**12)
    method = serializers.CharField(max_length=40)
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)
    sponsor_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    external_reference = serializers.RegexField(r'^[A-Za-z0-9._-]{0,30}$', required=False, allow_blank=True)


class StaffManualPaymentView(APIView):
    permission_classes = [HasPerm('finance.record_payment')]

    def post(self, request, number):
        s = ManualPaymentSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        payment = services.record_manual_payment(request.user, get_object_or_404(Invoice, number=number), **s.validated_data)
        return Response(payment_payload(Payment.objects.select_related('invoice').get(pk=payment.pk)), status=status.HTTP_201_CREATED)


class StaffPaymentListView(APIView):
    permission_classes = [HasPerm('finance.view')]

    def get(self, request):
        qs = Payment.objects.select_related('invoice')
        if request.query_params.get('status'):
            qs = qs.filter(status=request.query_params['status'])
        pager = AdminPagination()
        return pager.get_paginated_response([payment_payload(p) for p in pager.paginate_queryset(qs, request)])


class RefundSerializer(serializers.Serializer):
    amount_minor = serializers.IntegerField(min_value=1, max_value=10**12)
    reason = serializers.CharField(max_length=300)


class StaffRefundView(APIView):
    permission_classes = [HasPerm('finance.refund')]

    def post(self, request, reference):
        s = RefundSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        refund = services.record_refund(request.user, get_object_or_404(Payment, reference=reference), **s.validated_data)
        return Response({'amount_minor': refund.amount_minor, 'reason': refund.reason}, status=status.HTTP_201_CREATED)


class StaffReceiptView(APIView):
    permission_classes = [HasPerm('finance.view')]

    def get(self, request, reference):
        p = get_object_or_404(Payment.objects.select_related('invoice__user'), reference=reference, status=Payment.SUCCESS)
        return Response(receipt_payload(p))


class RevenueReportView(APIView):
    permission_classes = [HasPerm('finance.reports')]

    def get(self, request):
        try:
            end = date.fromisoformat(request.query_params.get('to', date.today().isoformat()))
            start = date.fromisoformat(request.query_params.get('from', (end - timedelta(days=30)).isoformat()))
        except ValueError:
            raise serializers.ValidationError({'detail': 'Dates must be YYYY-MM-DD.'})
        return Response(services.revenue_report(start, end))


class OutstandingReportView(APIView):
    permission_classes = [HasPerm('finance.reports')]

    def get(self, request):
        return Response(services.outstanding_balances())


class ReconciliationView(APIView):
    permission_classes = [HasPerm('finance.reports')]

    def get(self, request):
        return Response(services.reconciliation_report())


class FinanceAuditView(APIView):
    permission_classes = [HasPerm('finance.audit_view')]

    def get(self, request):
        qs = FinanceAuditLog.objects.select_related('actor')
        if request.query_params.get('action'):
            qs = qs.filter(action=request.query_params['action'])
        pager = AdminPagination()
        return pager.get_paginated_response([{'action': e.action, 'actor': e.actor.email if e.actor else None, 'object': f'{e.object_type}:{e.object_ref}',
                                              'detail': e.detail, 'at': e.created_at} for e in pager.paginate_queryset(qs, request)])
