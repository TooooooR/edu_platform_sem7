from django.apps import AppConfig


class LearningConfig(AppConfig):
    name = 'learning'
    verbose_name = 'Навчання'

    def ready(self):
        # Observer: attach observers to the application publisher (order matters)
        from .events import learning_publisher
        from .observers import CertificateObserver, NotificationObserver, ProgressObserver

        if not learning_publisher.observers:
            learning_publisher.subscribe(ProgressObserver())
            learning_publisher.subscribe(CertificateObserver(learning_publisher))
            learning_publisher.subscribe(NotificationObserver())
