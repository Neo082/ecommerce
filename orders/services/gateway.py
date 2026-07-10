from abc import ABC, abstractmethod


class PaymentGateway(ABC):

    @abstractmethod
    def request_payment(self, payment):
        """
        Create payment request and return gateway response.
        """
        pass

    @abstractmethod
    def verify_payment(self, payment, authority):
        """
        Verify payment with gateway.
        """
        pass
