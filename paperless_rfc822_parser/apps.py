from django.apps import AppConfig


class PaperlessRfc822ParserConfig(AppConfig):
    name = "paperless_rfc822_parser"
    verbose_name = "Paperless RFC822 Email Parser"

    def ready(self):
        from documents.signals import document_consumer_declaration

        from paperless_rfc822_parser.signals import rfc822_consumer_declaration

        document_consumer_declaration.connect(rfc822_consumer_declaration)
        AppConfig.ready(self)
