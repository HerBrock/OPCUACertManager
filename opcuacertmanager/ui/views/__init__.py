"""The screens of the main window, one module per screen."""

from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.views.batch_view import BatchView
from opcuacertmanager.ui.views.ca_view import CAView
from opcuacertmanager.ui.views.certificate_view import CertificateView
from opcuacertmanager.ui.views.log_view import LogView

__all__ = ["View", "CAView", "CertificateView", "BatchView", "LogView"]
