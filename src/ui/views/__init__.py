"""The screens of the main window, one module per screen."""

from src.ui.views.base import View
from src.ui.views.batch_view import BatchView
from src.ui.views.ca_view import CAView
from src.ui.views.certificate_view import CertificateView
from src.ui.views.log_view import LogView

__all__ = ["View", "CAView", "CertificateView", "BatchView", "LogView"]
