from django.urls import path

from . import views as v

patterns = [
    path('my/invoices/', v.MyInvoicesView.as_view()),
    path('my/invoices/<str:number>/', v.MyInvoiceDetailView.as_view()),
    path('my/invoices/<str:number>/pay/', v.PayView.as_view()),
    path('my/payments/', v.MyPaymentsView.as_view()),
    path('my/payments/<str:reference>/verify/', v.MyPaymentVerifyView.as_view()),
    path('my/payments/<str:reference>/receipt/', v.MyReceiptView.as_view()),
    path('webhooks/paystack/', v.PaystackWebhookView.as_view()),
    path('fee-items/', v.FeeItemListView.as_view()),
    path('fee-items/<int:pk>/', v.FeeItemDetailView.as_view()),
    path('invoices/', v.StaffInvoiceListView.as_view()),
    path('invoices/issue/', v.StaffInvoiceIssueView.as_view()),
    path('invoices/<str:number>/', v.StaffInvoiceDetailView.as_view()),
    path('invoices/<str:number>/void/', v.StaffInvoiceVoidView.as_view()),
    path('invoices/<str:number>/adjustments/', v.StaffAdjustmentView.as_view()),
    path('invoices/<str:number>/manual-payment/', v.StaffManualPaymentView.as_view()),
    path('payments/', v.StaffPaymentListView.as_view()),
    path('payments/<str:reference>/refunds/', v.StaffRefundView.as_view()),
    path('payments/<str:reference>/receipt/', v.StaffReceiptView.as_view()),
    path('reports/revenue/', v.RevenueReportView.as_view()),
    path('reports/outstanding/', v.OutstandingReportView.as_view()),
    path('reports/reconciliation/', v.ReconciliationView.as_view()),
    path('audit-log/', v.FinanceAuditView.as_view()),
]
public_patterns = [path('fees/', v.PublicFeesView.as_view())]
