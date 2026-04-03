def get_parser(*args, **kwargs):
    from paperless_rfc822_parser.parser import RFC822EmailParser

    return RFC822EmailParser(*args, **kwargs)


def rfc822_consumer_declaration(sender, **kwargs):
    return {
        "parser": get_parser,
        "weight": 25,
        "mime_types": {
            "message/rfc822": ".eml",
        },
    }
