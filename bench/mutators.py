from dataclasses import dataclass
from decimal import Decimal
from typing import Callable

from lxml import etree

NS = {
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
}
SELLER = "/*/cac:AccountingSupplierParty/cac:Party"
BUYER = "/*/cac:AccountingCustomerParty/cac:Party"
LINE1 = "/*/cac:InvoiceLine[1]"

Mutate = Callable[[bytes], bytes | None]


@dataclass(frozen=True)
class Mutator:
    name: str
    group: str           # missing-field | arithmetic | code-list | structure
    intended_rule: str   # a label only; KoSIT decides the ground truth
    apply: Mutate


def _first(root, xpath):
    nodes = root.xpath(xpath, namespaces=NS)
    return nodes[0] if nodes else None


def _dump(root) -> bytes:
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8")


def remove(xpath: str) -> Mutate:
    def apply(xml: bytes):
        root = etree.fromstring(xml)
        node = _first(root, xpath)
        if node is None:
            return None
        node.getparent().remove(node)
        return _dump(root)
    return apply


def set_text(xpath: str, change: Callable[[str], str]) -> Mutate:
    def apply(xml: bytes):
        root = etree.fromstring(xml)
        node = _first(root, xpath)
        if node is None or not (node.text or "").strip():
            return None
        node.text = change(node.text.strip())
        return _dump(root)
    return apply


def set_attr(xpath: str, attr: str, value: str) -> Mutate:
    def apply(xml: bytes):
        root = etree.fromstring(xml)
        node = _first(root, xpath)
        if node is None:
            return None
        node.set(attr, value)
        return _dump(root)
    return apply


def plus_one(text: str) -> str:
    return str(Decimal(text) + Decimal("1.00"))


def to(value: str) -> Callable[[str], str]:
    return lambda _old: value


def drop_closing_root_tag(xml: bytes):
    cut = xml.rstrip().rfind(b"</")
    return xml[:cut] if cut > 0 else None


MUTATORS = [
    # missing mandatory fields
    Mutator("remove_invoice_number", "missing-field", "BR-02", remove("/*/cbc:ID")),
    Mutator("remove_issue_date", "missing-field", "BR-03", remove("/*/cbc:IssueDate")),
    Mutator("remove_currency_code", "missing-field", "BR-05", remove("/*/cbc:DocumentCurrencyCode")),
    Mutator("remove_buyer_reference", "missing-field", "BR-DE-15", remove("/*/cbc:BuyerReference")),
    Mutator("remove_seller_name", "missing-field", "BR-06",
            remove(SELLER + "/cac:PartyLegalEntity/cbc:RegistrationName")),
    Mutator("remove_buyer_name", "missing-field", "BR-07",
            remove(BUYER + "/cac:PartyLegalEntity/cbc:RegistrationName")),
    Mutator("remove_seller_contact", "missing-field", "BR-DE-2", remove(SELLER + "/cac:Contact")),
    Mutator("remove_payment_means", "missing-field", "BR-DE-1", remove("/*/cac:PaymentMeans")),
    # arithmetic
    Mutator("line_total_mismatch", "arithmetic", "BR-CO-10",
            set_text("/*/cac:LegalMonetaryTotal/cbc:LineExtensionAmount", plus_one)),
    Mutator("line_amount_mismatch", "arithmetic", "BR-CO-10",
            set_text(LINE1 + "/cbc:LineExtensionAmount", plus_one)),
    Mutator("vat_total_mismatch", "arithmetic", "BR-CO-14",
            set_text("/*/cac:TaxTotal[cac:TaxSubtotal]/cbc:TaxAmount", plus_one)),
    Mutator("gross_mismatch", "arithmetic", "BR-CO-15",
            set_text("/*/cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount", plus_one)),
    # code lists
    Mutator("invalid_currency", "code-list", "BR-CL-04", set_text("/*/cbc:DocumentCurrencyCode", to("ABC"))),
    Mutator("invalid_invoice_type", "code-list", "BR-CL-01", set_text("/*/cbc:InvoiceTypeCode", to("999"))),
    Mutator("invalid_country", "code-list", "BR-CL-14",
            set_text(SELLER + "/cac:PostalAddress/cac:Country/cbc:IdentificationCode", to("XX"))),
    Mutator("invalid_unit_code", "code-list", "BR-CL-23",
            set_attr(LINE1 + "/cbc:InvoicedQuantity", "unitCode", "QQQ")),
    Mutator("invalid_vat_category", "code-list", "BR-CL-18",
            set_text(LINE1 + "/cac:Item/cac:ClassifiedTaxCategory/cbc:ID", to("Q"))),
    # structure
    Mutator("invalid_date_format", "structure", "XSD",
            set_text("/*/cbc:IssueDate", lambda t: t.replace("-", "/"))),
    Mutator("unclosed_tag", "structure", "WELLFORMEDNESS", drop_closing_root_tag),
]