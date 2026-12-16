"""The screens of the main window, one module per screen."""

from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.views.batch_view import BatchView
from opcuacertmanager.ui.views.ca_view import CAView
from opcuacertmanager.ui.views.certificate_view import CertificateView
from opcuacertmanager.ui.views.csr_view import CsrView
from opcuacertmanager.ui.views.inventory_view import InventoryView
from opcuacertmanager.ui.views.log_view import LogView
from opcuacertmanager.ui.views.overview_view import OverviewView

__all__ = ["BatchView", "CAView", "CertificateView", "CsrView", "InventoryView", "LogView", "OverviewView", "View"]
