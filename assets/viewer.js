/* E-Rechnung Viewer und Prüfer (nettum.de/e-rechnung-viewer/).
   Reads a ZUGFeRD PDF or an XRechnung XML file in the browser, shows it as an invoice and checks it.
   The file never leaves the page: no upload, no request. The rules follow the app's BRValidator (received invoices). */
(function () {
  'use strict';
  var RULES_DATE = '30.11.2026';
  var root = document.getElementById('viewer');
  if (!root) return;

  // ---------- small helpers ----------
  function h(tag, attrs) {
    var el = document.createElement(tag), i, k;
    if (attrs) for (k in attrs) {
      if (k === 'text') el.textContent = attrs[k];
      else if (k === 'class') el.className = attrs[k];
      else el.setAttribute(k, attrs[k]);
    }
    for (i = 2; i < arguments.length; i++) {
      var c = arguments[i];
      if (c == null || c === '') continue;
      el.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    }
    return el;
  }
  function kids(node, name) {
    var out = [];
    if (!node) return out;
    for (var c = node.firstElementChild; c; c = c.nextElementSibling) if (c.localName === name) out.push(c);
    return out;
  }
  function kid(node, name) { return kids(node, name)[0] || null; }
  function at(node, path) {
    var names = path.split('/');
    for (var i = 0; i < names.length && node; i++) node = kid(node, names[i]);
    return node || null;
  }
  function txt(node, path) {
    var n = path ? at(node, path) : node;
    return n ? n.textContent.replace(/\s+/g, ' ').trim() : '';
  }
  function num(node, path) {
    var s = txt(node, path);
    if (s === '') return null;
    var v = Number(s);
    return isFinite(v) ? v : null;
  }
  function near(a, b, tolerance) { return Math.abs(a - b) <= (tolerance || 0.005) + 1e-9; }
  function round2(v) { return Math.round((v + (v >= 0 ? 1e-9 : -1e-9)) * 100) / 100; }

  function money(v, currency) {
    if (v == null) return '';
    try { return new Intl.NumberFormat('de-DE', { style: 'currency', currency: currency || 'EUR' }).format(v); }
    catch (e) { return new Intl.NumberFormat('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v) + ' ' + (currency || ''); }
  }
  function plainNumber(v, digits) {
    if (v == null) return '';
    return new Intl.NumberFormat('de-DE', { minimumFractionDigits: 0, maximumFractionDigits: digits == null ? 4 : digits }).format(v);
  }
  function date(raw) {
    if (!raw) return '';
    var m = raw.match(/^(\d{4})-?(\d{2})-?(\d{2})/);
    return m ? m[3] + '.' + m[2] + '.' + m[1] : raw;
  }

  var UNITS = { C62: 'Stück', H87: 'Stück', XPP: 'Stück', EA: 'Stück', NAR: 'Stück', HUR: 'Std.', DAY: 'Tage', MIN: 'Min.', WEE: 'Wochen',
    MON: 'Monate', ANN: 'Jahre', KGM: 'kg', GRM: 'g', TNE: 't', MTR: 'm', KMT: 'km', MTK: 'm²', MTQ: 'm³', LTR: 'l', LS: 'pauschal',
    SET: 'Set', PR: 'Paar', KWH: 'kWh', P1: '%', XBX: 'Karton', XPK: 'Paket' };
  var TYPES = { '380': 'Rechnung', '381': 'Gutschrift (Rechnungskorrektur)', '384': 'Korrekturrechnung', '389': 'Gutschrift (Selbstfakturierung)',
    '326': 'Teilrechnung', '386': 'Anzahlungsrechnung', '875': 'Abschlagsrechnung', '876': 'Teilschlussrechnung', '877': 'Schlussrechnung', '751': 'Rechnungsinformation' };
  var MEANS = { '10': 'Barzahlung', '30': 'Überweisung', '42': 'Überweisung', '58': 'SEPA-Überweisung', '48': 'Kartenzahlung', '54': 'Kreditkarte',
    '55': 'Debitkarte', '49': 'Lastschrift', '59': 'SEPA-Lastschrift', '57': 'Dauerauftrag', '20': 'Scheck', '97': 'Verrechnung', '1': 'nicht festgelegt', 'ZZZ': 'vereinbart' };
  var CATEGORIES = { S: 'Regelsteuersatz', Z: 'Nullsatz', E: 'steuerbefreit', AE: 'Reverse Charge (§ 13b UStG)', K: 'innergemeinschaftliche Lieferung',
    G: 'Ausfuhr', O: 'nicht steuerbar', L: 'IGIC', M: 'IPSI' };

  // ---------- reading the file ----------
  function latin1(bytes, from, to) {
    var s = '', end = Math.min(to, bytes.length);
    for (var i = from; i < end; i += 8192) s += String.fromCharCode.apply(null, bytes.subarray(i, Math.min(i + 8192, end)));
    return s;
  }
  function indexOfBytes(bytes, needle, from) {
    outer: for (var i = from; i <= bytes.length - needle.length; i++) {
      for (var j = 0; j < needle.length; j++) if (bytes[i + j] !== needle.charCodeAt(j)) continue outer;
      return i;
    }
    return -1;
  }
  function inflate(bytes) {
    if (typeof DecompressionStream === 'undefined') return Promise.reject(new Error('alt'));
    var stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'));
    return new Response(stream).arrayBuffer().then(function (b) { return new Uint8Array(b); });
  }
  function looksLikeInvoice(text) {
    return /<(\w+:)?(CrossIndustryInvoice|Invoice|CreditNote|CrossIndustryDocument)[\s>]/.test(text);
  }
  /* The XML inside a ZUGFeRD / Factur-X PDF is an embedded file: a stream object. Streams are never packed into
     other objects, so the file can be found by walking the PDF's "stream … endstream" pairs. */
  function xmlFromPDF(bytes) {
    var found = [], pos = 0, jobs = [];
    if (indexOfBytes(bytes, '/Encrypt', 0) !== -1 && indexOfBytes(bytes, '/EmbeddedFile', 0) === -1) {
      return Promise.reject(new Error('Dieses PDF ist verschlüsselt. Bitte öffnen Sie es mit dem Kennwort und speichern Sie es ohne Schutz.'));
    }
    while (true) {
      var s = indexOfBytes(bytes, 'stream', pos);
      if (s === -1) break;
      pos = s + 6;
      if (s >= 3 && latin1(bytes, s - 3, s) === 'end') continue;
      var dataStart = s + 6;
      if (bytes[dataStart] === 13) dataStart++;
      if (bytes[dataStart] === 10) dataStart++;
      var dictStart = Math.max(0, s - 1500);
      var before = latin1(bytes, dictStart, s);
      var objAt = before.lastIndexOf(' obj');
      var dict = objAt === -1 ? before : before.slice(objAt);
      var end = -1, len = dict.match(/\/Length\s+(\d+)(?!\s+\d+\s+R)/);
      if (len) {
        var guess = dataStart + Number(len[1]);
        if (/^\s*endstream/.test(latin1(bytes, guess, guess + 16))) end = guess;
      }
      if (end === -1) {
        end = indexOfBytes(bytes, 'endstream', dataStart);
        if (end === -1) break;
        if (bytes[end - 1] === 10) end--;
        if (bytes[end - 1] === 13) end--;
      }
      pos = end + 9;
      var isFile = /\/EmbeddedFile|\/Subtype\s*\/(text#2Fxml|application#2Fxml)/i.test(dict);
      var size = end - dataStart;
      if (!isFile && (size > 400000 || /\/Subtype\s*\/Image|\/FontFile|\/Length1/.test(dict))) continue;
      (function (data, flate, isFile) {
        var job = (flate ? inflate(data) : Promise.resolve(data)).then(function (plain) {
          var head = new TextDecoder('utf-8').decode(plain.subarray(0, Math.min(plain.length, 3000)));
          if (looksLikeInvoice(head)) found.push({ bytes: plain, isFile: isFile });
        }).catch(function () {});
        jobs.push(job);
      })(bytes.subarray(dataStart, end), /\/FlateDecode/.test(dict), isFile);
    }
    return Promise.all(jobs).then(function () {
      if (!found.length) throw new Error('In diesem PDF steckt keine E-Rechnung: Es ist ein gewöhnliches PDF ohne eingebettete XML-Datei. Nach § 14 UStG ist das eine „sonstige Rechnung“.');
      found.sort(function (a, b) { return (b.isFile ? 1 : 0) - (a.isFile ? 1 : 0); });
      return found[0].bytes;
    });
  }
  function decodeXML(bytes) {
    var head = latin1(bytes, 0, 200), enc = head.match(/encoding=["']([\w-]+)["']/i), name = enc ? enc[1] : 'utf-8';
    if (bytes[0] === 0xFF && bytes[1] === 0xFE) name = 'utf-16le';
    if (bytes[0] === 0xFE && bytes[1] === 0xFF) name = 'utf-16be';
    try { return new TextDecoder(name).decode(bytes); } catch (e) { return new TextDecoder('utf-8').decode(bytes); }
  }
  function parseXML(text) {
    if (text.replace(/^[\uFEFF\s]+/, '').charAt(0) !== '<') throw new Error('Die Datei ist weder ein PDF noch eine XML-Datei. Eine E-Rechnung ist ein ZUGFeRD-PDF oder eine XRechnung mit der Endung .xml.');
    if (/<!DOCTYPE/i.test(text.slice(0, 4000))) throw new Error('Die Datei enthält eine DOCTYPE-Angabe. Eine E-Rechnung hat keine; die Datei wird deshalb nicht geöffnet.');
    var doc = new DOMParser().parseFromString(text, 'application/xml');
    if (doc.getElementsByTagName('parsererror').length) throw new Error('Die XML-Datei ist nicht wohlgeformt und lässt sich nicht lesen. Bitte fordern Sie die Rechnung beim Aussteller neu an.');
    var top = doc.documentElement;
    if (top.localName === 'CrossIndustryInvoice') return readCII(top);
    if (top.localName === 'Invoice' || top.localName === 'CreditNote') return readUBL(top, top.localName === 'CreditNote');
    if (top.localName === 'CrossIndustryDocument') throw new Error('Das ist eine ZUGFeRD-1-Rechnung von vor 2019. Sie erfüllt die Norm EN 16931 nicht; seit 2025 gilt sie nicht als E-Rechnung.');
    throw new Error('Die Datei ist XML, aber keine E-Rechnung: Erwartet wird XRechnung oder ZUGFeRD (UN/CEFACT CII oder UBL).');
  }

  // ---------- the invoice as one model ----------
  function profileOf(id) {
    var s = (id || '').toLowerCase();
    if (!s) return { name: 'ohne Profilangabe', xrechnung: false, lines: true };
    if (s.indexOf('xrechnung') !== -1) {
      var v = s.match(/xrechnung_(\d+\.\d+)/);
      return { name: 'XRechnung' + (v ? ' ' + v[1] : ''), xrechnung: true, lines: true };
    }
    if (s.indexOf('extended') !== -1) return { name: 'ZUGFeRD / Factur-X EXTENDED', xrechnung: false, lines: true };
    if (s.indexOf('basicwl') !== -1) return { name: 'ZUGFeRD / Factur-X BASIC WL', xrechnung: false, lines: false };
    if (s.indexOf('minimum') !== -1) return { name: 'ZUGFeRD / Factur-X MINIMUM', xrechnung: false, lines: false };
    if (s.indexOf(':basic') !== -1) return { name: 'ZUGFeRD / Factur-X BASIC', xrechnung: false, lines: true };
    if (s.indexOf('peppol') !== -1) return { name: 'Peppol BIS Billing', xrechnung: false, lines: true };
    if (s.indexOf('en16931') !== -1) return { name: 'EN 16931', xrechnung: false, lines: true };
    return { name: id, xrechnung: false, lines: true };
  }

  function ciiParty(n) {
    var p = { name: txt(n, 'Name'), id: txt(n, 'ID') || txt(n, 'GlobalID'), register: txt(n, 'SpecifiedLegalOrganization/ID'),
      street: [txt(n, 'PostalTradeAddress/LineOne'), txt(n, 'PostalTradeAddress/LineTwo'), txt(n, 'PostalTradeAddress/LineThree')].filter(Boolean).join(', '),
      zip: txt(n, 'PostalTradeAddress/PostcodeCode'), city: txt(n, 'PostalTradeAddress/CityName'), country: txt(n, 'PostalTradeAddress/CountryID'),
      contact: txt(n, 'DefinedTradeContact/PersonName') || txt(n, 'DefinedTradeContact/DepartmentName'),
      phone: txt(n, 'DefinedTradeContact/TelephoneUniversalCommunication/CompleteNumber'),
      email: txt(n, 'DefinedTradeContact/EmailURIUniversalCommunication/URIID'),
      endpoint: txt(n, 'URIUniversalCommunication/URIID'), vat: '', tax: '' };
    kids(n, 'SpecifiedTaxRegistration').forEach(function (r) {
      var id = kid(r, 'ID'), scheme = id ? id.getAttribute('schemeID') : '';
      if (scheme === 'VA') p.vat = txt(id); else if (scheme === 'FC') p.tax = txt(id);
    });
    return p;
  }
  function ciiAllowance(n) {
    return { charge: txt(n, 'ChargeIndicator/Indicator') === 'true', amount: num(n, 'ActualAmount') || 0, reason: txt(n, 'Reason') };
  }
  function readCII(top) {
    var ctx = kid(top, 'ExchangedDocumentContext'), head = kid(top, 'ExchangedDocument'), tx = kid(top, 'SupplyChainTradeTransaction');
    var agr = kid(tx, 'ApplicableHeaderTradeAgreement'), del = kid(tx, 'ApplicableHeaderTradeDelivery'), set = kid(tx, 'ApplicableHeaderTradeSettlement');
    var sum = kid(set, 'SpecifiedTradeSettlementHeaderMonetarySummation');
    var inv = { syntax: 'UN/CEFACT CII', spec: txt(ctx, 'GuidelineSpecifiedDocumentContextParameter/ID'), number: txt(head, 'ID'), type: txt(head, 'TypeCode'),
      issued: txt(head, 'IssueDateTime/DateTimeString'), currency: txt(set, 'InvoiceCurrencyCode'), buyerRef: txt(agr, 'BuyerReference'),
      order: txt(agr, 'BuyerOrderReferencedDocument/IssuerAssignedID'), preceding: txt(set, 'InvoiceReferencedDocument/IssuerAssignedID'),
      notes: kids(head, 'IncludedNote').map(function (n) { return txt(n, 'Content'); }).filter(Boolean),
      seller: ciiParty(kid(agr, 'SellerTradeParty')), buyer: ciiParty(kid(agr, 'BuyerTradeParty')),
      delivered: txt(del, 'ActualDeliverySupplyChainEvent/OccurrenceDateTime/DateTimeString'),
      periodStart: txt(set, 'BillingSpecifiedPeriod/StartDateTime/DateTimeString'), periodEnd: txt(set, 'BillingSpecifiedPeriod/EndDateTime/DateTimeString'),
      due: '', terms: [], reference: txt(set, 'PaymentReference'), means: [], lines: [], allowances: [], taxes: [], hasTotals: !!sum };
    kids(set, 'SpecifiedTradePaymentTerms').forEach(function (t) {
      if (!inv.due) inv.due = txt(t, 'DueDateDateTime/DateTimeString');
      if (txt(t, 'Description')) inv.terms.push(txt(t, 'Description'));
    });
    kids(set, 'SpecifiedTradeSettlementPaymentMeans').forEach(function (m) {
      inv.means.push({ code: txt(m, 'TypeCode'), iban: txt(m, 'PayeePartyCreditorFinancialAccount/IBANID'), holder: txt(m, 'PayeePartyCreditorFinancialAccount/AccountName'),
        bic: txt(m, 'PayeeSpecifiedCreditorFinancialInstitution/BICID'), debtorIban: txt(m, 'PayerPartyDebtorFinancialAccount/IBANID') });
    });
    kids(set, 'SpecifiedTradeAllowanceCharge').forEach(function (a) { inv.allowances.push(ciiAllowance(a)); });
    kids(set, 'ApplicableTradeTax').forEach(function (t) {
      inv.taxes.push({ category: txt(t, 'CategoryCode'), rate: num(t, 'RateApplicablePercent'), basis: num(t, 'BasisAmount'), tax: num(t, 'CalculatedAmount'),
        reason: txt(t, 'ExemptionReason') });
    });
    kids(tx, 'IncludedSupplyChainTradeLineItem').forEach(function (l) {
      var a = kid(l, 'SpecifiedLineTradeAgreement'), s = kid(l, 'SpecifiedLineTradeSettlement'), q = at(l, 'SpecifiedLineTradeDelivery/BilledQuantity');
      inv.lines.push({ id: txt(l, 'AssociatedDocumentLineDocument/LineID'), name: txt(l, 'SpecifiedTradeProduct/Name'),
        description: txt(l, 'SpecifiedTradeProduct/Description'), quantity: q ? num(q) : null, unit: q ? (q.getAttribute('unitCode') || '') : '',
        price: num(a, 'NetPriceProductTradePrice/ChargeAmount'), baseQuantity: num(a, 'NetPriceProductTradePrice/BasisQuantity'),
        net: num(s, 'SpecifiedTradeSettlementLineMonetarySummation/LineTotalAmount'), category: txt(s, 'ApplicableTradeTax/CategoryCode'),
        rate: num(s, 'ApplicableTradeTax/RateApplicablePercent'), allowances: kids(s, 'SpecifiedTradeAllowanceCharge').map(ciiAllowance) });
    });
    inv.totals = { lines: num(sum, 'LineTotalAmount'), allowance: num(sum, 'AllowanceTotalAmount'), charge: num(sum, 'ChargeTotalAmount'),
      net: num(sum, 'TaxBasisTotalAmount'), tax: null, gross: num(sum, 'GrandTotalAmount'), prepaid: num(sum, 'TotalPrepaidAmount'),
      rounding: num(sum, 'RoundingAmount'), payable: num(sum, 'DuePayableAmount') };
    var taxTotals = kids(sum, 'TaxTotalAmount');
    for (var i = 0; i < taxTotals.length; i++) {
      var cur = taxTotals[i].getAttribute('currencyID');
      if (!cur || cur === inv.currency || taxTotals.length === 1) { inv.totals.tax = num(taxTotals[i]); break; }
    }
    inv.mandate = txt(kid(set, 'SpecifiedTradePaymentTerms'), 'DirectDebitMandateID');
    inv.creditorId = txt(set, 'CreditorReferenceID');
    return inv;
  }

  function ublParty(n) {
    var legal = kid(n, 'PartyLegalEntity'), addr = kid(n, 'PostalAddress'), c = kid(n, 'Contact');
    var p = { name: txt(legal, 'RegistrationName') || txt(n, 'PartyName/Name'), id: txt(n, 'PartyIdentification/ID'), register: txt(legal, 'CompanyID'),
      street: [txt(addr, 'StreetName'), txt(addr, 'AdditionalStreetName'), txt(addr, 'AddressLine/Line')].filter(Boolean).join(', '),
      zip: txt(addr, 'PostalZone'), city: txt(addr, 'CityName'), country: txt(addr, 'Country/IdentificationCode'),
      contact: txt(c, 'Name'), phone: txt(c, 'Telephone'), email: txt(c, 'ElectronicMail'), endpoint: txt(n, 'EndpointID'), vat: '', tax: '' };
    kids(n, 'PartyTaxScheme').forEach(function (s) {
      var id = txt(s, 'CompanyID'), scheme = txt(s, 'TaxScheme/ID').toUpperCase();
      if (scheme === 'FC') p.tax = id; else if (!p.vat) p.vat = id;
    });
    return p;
  }
  function ublAllowance(n) {
    return { charge: txt(n, 'ChargeIndicator') === 'true', amount: num(n, 'Amount') || 0, reason: txt(n, 'AllowanceChargeReason') };
  }
  function readUBL(top, credit) {
    var sum = kid(top, 'LegalMonetaryTotal');
    var inv = { syntax: 'UBL 2.1', spec: txt(top, 'CustomizationID'), number: txt(top, 'ID'), type: txt(top, credit ? 'CreditNoteTypeCode' : 'InvoiceTypeCode'),
      issued: txt(top, 'IssueDate'), currency: txt(top, 'DocumentCurrencyCode'), buyerRef: txt(top, 'BuyerReference'), order: txt(top, 'OrderReference/ID'),
      preceding: txt(top, 'BillingReference/InvoiceDocumentReference/ID'), notes: kids(top, 'Note').map(function (n) { return txt(n); }).filter(Boolean),
      seller: ublParty(at(top, 'AccountingSupplierParty/Party')), buyer: ublParty(at(top, 'AccountingCustomerParty/Party')),
      delivered: txt(top, 'Delivery/ActualDeliveryDate'), periodStart: txt(top, 'InvoicePeriod/StartDate'), periodEnd: txt(top, 'InvoicePeriod/EndDate'),
      due: txt(top, 'DueDate') || txt(top, 'PaymentMeans/PaymentDueDate'), terms: kids(top, 'PaymentTerms').map(function (t) { return txt(t, 'Note'); }).filter(Boolean),
      reference: txt(top, 'PaymentMeans/PaymentID'), means: [], lines: [], allowances: kids(top, 'AllowanceCharge').map(ublAllowance), taxes: [],
      hasTotals: !!sum, mandate: txt(top, 'PaymentMeans/PaymentMandate/ID'), creditorId: '' };
    kids(top, 'PaymentMeans').forEach(function (m) {
      inv.means.push({ code: txt(m, 'PaymentMeansCode'), iban: txt(m, 'PayeeFinancialAccount/ID'), holder: txt(m, 'PayeeFinancialAccount/Name'),
        bic: txt(m, 'PayeeFinancialAccount/FinancialInstitutionBranch/ID'), debtorIban: txt(m, 'PaymentMandate/PayerFinancialAccount/ID') });
    });
    var taxTotal = null;
    kids(top, 'TaxTotal').forEach(function (t) {
      var subs = kids(t, 'TaxSubtotal');
      if (subs.length || taxTotal == null) {
        if (subs.length || taxTotal == null) taxTotal = num(t, 'TaxAmount');
        subs.forEach(function (s) {
          inv.taxes.push({ category: txt(s, 'TaxCategory/ID'), rate: num(s, 'TaxCategory/Percent'), basis: num(s, 'TaxableAmount'), tax: num(s, 'TaxAmount'),
            reason: txt(s, 'TaxCategory/TaxExemptionReason') });
        });
      }
    });
    kids(top, credit ? 'CreditNoteLine' : 'InvoiceLine').forEach(function (l) {
      var q = kid(l, credit ? 'CreditedQuantity' : 'InvoicedQuantity'), item = kid(l, 'Item');
      inv.lines.push({ id: txt(l, 'ID'), name: txt(item, 'Name'), description: txt(item, 'Description'), quantity: q ? num(q) : null,
        unit: q ? (q.getAttribute('unitCode') || '') : '', price: num(l, 'Price/PriceAmount'), baseQuantity: num(l, 'Price/BaseQuantity'),
        net: num(l, 'LineExtensionAmount'), category: txt(item, 'ClassifiedTaxCategory/ID'), rate: num(item, 'ClassifiedTaxCategory/Percent'),
        allowances: kids(l, 'AllowanceCharge').map(ublAllowance) });
    });
    inv.totals = { lines: num(sum, 'LineExtensionAmount'), allowance: num(sum, 'AllowanceTotalAmount'), charge: num(sum, 'ChargeTotalAmount'),
      net: num(sum, 'TaxExclusiveAmount'), tax: taxTotal, gross: num(sum, 'TaxInclusiveAmount'), prepaid: num(sum, 'PrepaidAmount'),
      rounding: num(sum, 'PayableRoundingAmount'), payable: num(sum, 'PayableAmount') };
    return inv;
  }

  // ---------- the check ----------
  function validIBAN(raw) {
    var iban = raw.toUpperCase().replace(/\s+/g, '');
    if (!/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(iban)) return false;
    var moved = iban.slice(4) + iban.slice(0, 4), rest = 0;
    for (var i = 0; i < moved.length; i++) {
      var c = moved.charCodeAt(i);
      rest = c >= 65 ? (rest * 100 + c - 55) % 97 : (rest * 10 + c - 48) % 97;
    }
    return rest === 1;
  }
  function validVAT(raw) {
    var v = raw.toUpperCase().replace(/\s+/g, '');
    if (v.indexOf('DE') === 0) return /^DE\d{9}$/.test(v);
    return /^[A-Z]{2}[A-Z0-9]{6,12}$/.test(v);
  }
  var CHECKED = [
    ['BR-1 bis BR-5', 'Profilangabe, Rechnungsnummer, Rechnungsdatum, Rechnungsart und Währung sind vorhanden'],
    ['BR-6 bis BR-11', 'Name und Land von Rechnungssteller und Rechnungsempfänger'],
    ['§ 14 Abs. 4 UStG', 'Vollständige Anschrift beider Seiten, Steuernummer oder USt-IdNr. des Rechnungsstellers'],
    ['BR-CO-26', 'Der Rechnungssteller nennt USt-IdNr., Kennung oder Registernummer'],
    ['BR-16, BR-21 bis BR-27', 'Mindestens eine Position; jede Position hat Nummer, Bezeichnung, Menge, Einheit, Preis und Betrag'],
    ['Positionen', 'Menge mal Einzelpreis ergibt den Betrag der Position'],
    ['BR-CO-10 bis BR-CO-16', 'Summe der Positionen, Nettobetrag, Umsatzsteuer, Bruttobetrag und Zahlbetrag stimmen überein'],
    ['BR-CO-17, BR-CO-18', 'Umsatzsteuer je Steuersatz ist richtig gerechnet; es gibt eine Aufschlüsselung'],
    ['BR-S, BR-AE, BR-E', 'Steuerkategorien: Regelsatz, Reverse Charge und Steuerbefreiung haben ihre Pflichtangaben'],
    ['BR-CO-25', 'Bei offenem Betrag steht ein Fälligkeitsdatum oder eine Zahlungsbedingung'],
    ['BR-61, IBAN', 'Bei Überweisung ist eine IBAN angegeben, und ihre Prüfziffer stimmt (ISO 13616)'],
    ['BR-DE-1 bis BR-DE-17', 'XRechnung: Leitweg-ID, Ansprechpartner, Telefon, E-Mail, Ort und PLZ, Zahlungsanweisung, Rechnungsart'],
    ['PEPPOL-EN16931-R010, R020', 'XRechnung: elektronische Adresse von Rechnungssteller und Rechnungsempfänger']
  ];
  function check(inv) {
    var issues = [], P = profileOf(inv.spec), T = inv.totals, s = inv.seller, b = inv.buyer;
    function err(code, text) { issues.push({ code: code, level: 'error', text: text }); }
    function warn(code, text) { issues.push({ code: code, level: 'warning', text: text }); }

    if (!inv.spec) err('BR-1', 'Die Profilangabe (BT-24) fehlt. Sie sagt, nach welchem Standard die Rechnung geschrieben ist.');
    if (!inv.number) err('BR-2', 'Die Rechnungsnummer (BT-1) fehlt (§ 14 Abs. 4 Nr. 4 UStG).');
    if (!inv.issued) err('BR-3', 'Das Rechnungsdatum (BT-2) fehlt.');
    if (!inv.type) err('BR-4', 'Die Rechnungsart (BT-3) fehlt.');
    if (!inv.currency) err('BR-5', 'Die Währung (BT-5) fehlt.');
    if (!P.lines) warn('§ 14 UStG', 'Das Profil ' + P.name + ' enthält keine Rechnungspositionen. In Deutschland gilt es nicht als E-Rechnung; erst ab dem Profil BASIC sind alle Pflichtangaben enthalten.');

    if (!s.name) err('BR-6', 'Der Name des Rechnungsstellers (BT-27) fehlt.');
    if (!/^[A-Z]{2}$/.test(s.country)) err('BR-9', 'Das Land des Rechnungsstellers (BT-40) fehlt oder ist kein Ländercode mit zwei Buchstaben.');
    if (!b.name) err('BR-7', 'Der Name des Rechnungsempfängers (BT-44) fehlt.');
    if (P.lines && !/^[A-Z]{2}$/.test(b.country)) err('BR-11', 'Das Land des Rechnungsempfängers (BT-55) fehlt oder ist kein Ländercode mit zwei Buchstaben.');

    var german = s.country === 'DE';
    if (P.lines && (!s.street || !s.zip || !s.city)) {
      if (P.xrechnung && (!s.city || !s.zip)) err(!s.city ? 'BR-DE-3' : 'BR-DE-4', 'Ort und Postleitzahl des Rechnungsstellers (BT-37, BT-38) sind für XRechnung Pflicht.');
      else if (german) err('§ 14 Abs. 4 Nr. 1 UStG', 'Die vollständige Anschrift des Rechnungsstellers (Straße, PLZ, Ort) fehlt.');
    }
    if (P.lines && (!b.street || !b.zip || !b.city)) {
      if (P.xrechnung && (!b.city || !b.zip)) err(!b.city ? 'BR-DE-8' : 'BR-DE-9', 'Ort und Postleitzahl des Rechnungsempfängers (BT-52, BT-53) sind für XRechnung Pflicht.');
      else if (german) err('§ 14 Abs. 4 Nr. 1 UStG', 'Die vollständige Anschrift des Rechnungsempfängers (Straße, PLZ, Ort) fehlt.');
    }
    if (!s.vat && !s.tax && (german || P.xrechnung)) err(P.xrechnung ? 'BR-DE-16' : '§ 14 Abs. 4 Nr. 2 UStG', 'Steuernummer (BT-32) oder USt-IdNr. (BT-31) des Rechnungsstellers fehlt.');
    if (!s.vat && !s.id && !s.register) err('BR-CO-26', 'Der Rechnungssteller nennt weder USt-IdNr. (BT-31) noch Kennung (BT-29) oder Registernummer (BT-30). Nach EN 16931 reicht die Steuernummer allein nicht.');
    if (s.vat && !validVAT(s.vat)) warn('BT-31', 'Die USt-IdNr. des Rechnungsstellers (' + s.vat + ') hat nicht die übliche Form: Ländercode, bei deutschen Nummern gefolgt von 9 Ziffern.');

    // lines
    var lineSum = 0, haveLineNets = true;
    if (P.lines && !inv.lines.length) err('BR-16', 'Die Rechnung enthält keine Rechnungsposition (BG-25).');
    inv.lines.forEach(function (l, i) {
      var n = 'Position ' + (l.id || i + 1);
      if (!l.id) err('BR-21', 'Position ' + (i + 1) + ' hat keine Positionsnummer (BT-126).');
      if (!l.name) err('BR-25', n + ' hat keine Bezeichnung (BT-153).');
      if (l.quantity == null) err('BR-22', n + ' hat keine Menge (BT-129).');
      else if (!l.unit) err('BR-23', n + ' hat keine Einheit zur Menge (BT-130).');
      if (l.price == null) err('BR-26', n + ' hat keinen Einzelpreis (BT-146).');
      else if (l.price < 0) err('BR-27', n + ': Der Einzelpreis (BT-146) ist negativ.');
      if (l.net == null) { err('BR-24', n + ' hat keinen Nettobetrag (BT-131).'); haveLineNets = false; }
      else lineSum += l.net;
      if (!l.category) err('BR-CO-4', n + ' hat keine Umsatzsteuerkategorie (BT-151).');
      if (l.net != null && l.quantity != null && l.price != null) {
        var expected = l.quantity * l.price / (l.baseQuantity || 1);
        l.allowances.forEach(function (a) { expected += a.charge ? a.amount : -a.amount; });
        if (!near(l.net, round2(expected), 0.011)) warn('BT-131', n + ': Menge mal Einzelpreis ergibt ' + money(round2(expected), inv.currency) + ', die Rechnung nennt ' + money(l.net, inv.currency) + '.');
      }
    });

    // totals
    if (!inv.hasTotals || T.net == null || T.gross == null || T.payable == null) {
      err('BR-13', 'Die Gesamtbeträge fehlen: Nettobetrag (BT-109), Bruttobetrag (BT-112) oder Zahlbetrag (BT-115).');
    } else {
      var allow = T.allowance || 0, charge = T.charge || 0, tax = T.tax || 0;
      if (P.lines && T.lines == null) err('BR-12', 'Die Summe der Positionen (BT-106) fehlt.');
      if (T.lines != null) {
        if (inv.lines.length && haveLineNets && !near(T.lines, round2(lineSum))) err('BR-CO-10', 'Die Summe der Positionen (BT-106) ist ' + money(T.lines, inv.currency) + ', die Positionen ergeben zusammen ' + money(round2(lineSum), inv.currency) + '.');
        if (!near(T.net, round2(T.lines - allow + charge))) err('BR-CO-13', 'Der Nettobetrag (BT-109) passt nicht zur Summe der Positionen abzüglich Rabatten und zuzüglich Zuschlägen.');
      }
      var docAllow = 0, docCharge = 0;
      inv.allowances.forEach(function (a) { if (a.charge) docCharge += a.amount; else docAllow += a.amount; });
      if (P.lines && !near(allow, round2(docAllow))) err('BR-CO-11', 'Die Summe der Rabatte (BT-107) passt nicht zu den einzelnen Rabatten der Rechnung.');
      if (P.lines && !near(charge, round2(docCharge))) err('BR-CO-12', 'Die Summe der Zuschläge (BT-108) passt nicht zu den einzelnen Zuschlägen der Rechnung.');
      if (!near(T.gross, round2(T.net + tax))) err('BR-CO-15', 'Der Bruttobetrag (BT-112) ist nicht Nettobetrag (BT-109) plus Umsatzsteuer (BT-110). Bitte klären Sie die Rechnung mit dem Aussteller.');
      if (!near(T.payable, round2(T.gross - (T.prepaid || 0) + (T.rounding || 0)))) err('BR-CO-16', 'Der Zahlbetrag (BT-115) passt nicht zu Bruttobetrag, Anzahlungen und Rundung. Bitte klären Sie die Rechnung mit dem Aussteller.');
      if (T.payable > 0 && !inv.due && !inv.terms.length) err('BR-CO-25', 'Es ist ein Betrag offen, aber weder Fälligkeitsdatum (BT-9) noch Zahlungsbedingungen (BT-20) sind angegeben.');
    }

    // VAT breakdown
    if (P.lines && !inv.taxes.length) err('BR-CO-18', 'Die Aufschlüsselung der Umsatzsteuer (BG-23) fehlt.');
    var taxSum = 0, basisSum = 0, haveTax = inv.taxes.length > 0;
    inv.taxes.forEach(function (t) {
      var label = (CATEGORIES[t.category] || t.category || '?') + (t.rate != null ? ' ' + plainNumber(t.rate, 2) + ' %' : '');
      if (t.basis == null || t.tax == null) { err('BR-45', 'Zur Steuerzeile „' + label + '“ fehlt Bemessungsgrundlage (BT-116) oder Steuerbetrag (BT-117).'); haveTax = false; return; }
      taxSum += t.tax; basisSum += t.basis;
      if (!t.category) err('BR-47', 'Eine Zeile der Umsatzsteuer-Aufschlüsselung hat keine Kategorie (BT-118).');
      var expected = round2(t.basis * (t.rate || 0) / 100);
      if (!near(t.tax, expected, 0.011)) {
        (Math.abs(t.tax - expected) >= 1 ? err : warn)('BR-CO-17', 'Umsatzsteuer „' + label + '“: ' + plainNumber(t.rate || 0, 2) + ' % von ' + money(t.basis, inv.currency) + ' sind ' + money(expected, inv.currency) + ', die Rechnung nennt ' + money(t.tax, inv.currency) + '.');
      }
      if (t.category === 'S' && !(t.rate > 0)) err('BR-S-05', 'Für den Regelsteuersatz muss ein Steuersatz über 0 % angegeben sein (BT-119).');
      if ((t.category === 'AE' || t.category === 'E' || t.category === 'Z' || t.category === 'K' || t.category === 'G' || t.category === 'O') && t.tax !== 0) err('BR-' + t.category + '-09', 'Steuerzeile „' + label + '“: Der Steuerbetrag muss 0 sein.');
      if ((t.category === 'E' || t.category === 'AE' || t.category === 'K' || t.category === 'G' || t.category === 'O') && !t.reason) err('BR-' + t.category + '-10', 'Steuerzeile „' + label + '“: Der Grund der Steuerbefreiung (BT-120) fehlt.');
      if (t.category === 'AE') {
        if (!b.vat && !b.register) err('BR-AE-02', 'Bei Reverse Charge (§ 13b UStG) muss die USt-IdNr. des Leistungsempfängers (BT-48) angegeben sein.');
        if (!s.vat && !s.tax) err('BR-AE-02', 'Bei Reverse Charge muss der Rechnungssteller seine USt-IdNr. (BT-31) oder Steuernummer (BT-32) nennen.');
      }
      if (t.category === 'S' && !s.vat && !s.tax) err('BR-S-02', 'Die Rechnung weist Umsatzsteuer aus; dafür muss der Rechnungssteller USt-IdNr. (BT-31) oder Steuernummer (BT-32) nennen.');
    });
    if (haveTax && T.tax != null && !near(T.tax, round2(taxSum))) err('BR-CO-14', 'Die Umsatzsteuer gesamt (BT-110) ist ' + money(T.tax, inv.currency) + ', die Steuerzeilen ergeben zusammen ' + money(round2(taxSum), inv.currency) + '.');
    if (haveTax && T.net != null && !near(T.net, round2(basisSum))) warn('BT-109', 'Der Nettobetrag (BT-109) ist ' + money(T.net, inv.currency) + ', die Bemessungsgrundlagen der Steuerzeilen ergeben zusammen ' + money(round2(basisSum), inv.currency) + '.');

    // payment
    var transfer = false, iban = '';
    inv.means.forEach(function (m) {
      if (m.code === '30' || m.code === '58' || m.code === '42') transfer = true;
      if (m.iban && !iban) iban = m.iban;
      if (!m.code) err('BR-49', 'Eine Zahlungsanweisung hat keinen Code für die Zahlungsart (BT-81).');
    });
    if (transfer && !iban) err('BR-61', 'Die Rechnung nennt Überweisung als Zahlungsart, aber kein Konto (BT-84).');
    if (iban && /^[A-Za-z]{2}\d{2}/.test(iban.replace(/\s+/g, '')) && !validIBAN(iban)) err('IBAN', 'Die IBAN in der Rechnung (' + iban + ') hat eine ungültige Prüfziffer. Bitte nicht überweisen, sondern beim Aussteller nachfragen.');
    else if (!iban && !inv.means.length && !P.xrechnung && T.payable > 0) warn('BG-16', 'Die Rechnung nennt keine IBAN; ein GiroCode ist deshalb nicht möglich.');
    inv.means.forEach(function (m) {
      if (m.debtorIban && !validIBAN(m.debtorIban)) err('IBAN', 'Die IBAN des Zahlers (' + m.debtorIban + ') hat eine ungültige Prüfziffer.');
      if ((m.code === '59' || m.code === '49') && P.xrechnung && !inv.mandate) err('BR-DE-29', 'Für die Lastschrift fehlt die Mandatsreferenz (BT-89).');
    });

    // XRechnung
    if (P.xrechnung) {
      if (!inv.buyerRef) err('BR-DE-15', 'Für XRechnung ist die Leitweg-ID bzw. Käuferreferenz (BT-10) Pflicht.');
      if (!s.contact || !s.phone || !s.email) err('BR-DE-2', 'Für XRechnung sind Ansprechpartner (BT-41), Telefon (BT-42) und E-Mail (BT-43) des Rechnungsstellers Pflicht.');
      if (!inv.means.length) err('BR-DE-1', 'Für XRechnung sind Zahlungsanweisungen (BG-16) Pflicht; die Rechnung enthält keine.');
      if (!b.endpoint) err('PEPPOL-EN16931-R010', 'Für XRechnung ist die elektronische Adresse des Rechnungsempfängers (BT-49) Pflicht.');
      if (!s.endpoint) err('PEPPOL-EN16931-R020', 'Für XRechnung ist die elektronische Adresse des Rechnungsstellers (BT-34) Pflicht.');
      if (inv.type && ['326', '380', '384', '389', '381', '875', '876', '877'].indexOf(inv.type) === -1) warn('BR-DE-17', 'Die Rechnungsart ' + inv.type + ' ist für XRechnung nicht vorgesehen.');
    }
    return issues;
  }

  // ---------- showing it ----------
  function partyBox(title, p) {
    var box = h('div', { class: 'vw-party' }, h('h4', { text: title }), h('p', { class: 'vw-name', text: p.name || '(kein Name)' }));
    var lines = [p.street, [p.zip, p.city].filter(Boolean).join(' '), p.country && p.country !== 'DE' ? p.country : ''].filter(Boolean);
    box.appendChild(h('p', { text: lines.join('\n') }));
    var facts = [['USt-IdNr.', p.vat], ['Steuernummer', p.tax], ['Registernummer', p.register], ['Ansprechpartner', p.contact], ['Telefon', p.phone], ['E-Mail', p.email],
      ['Elektronische Adresse', p.endpoint !== p.email ? p.endpoint : '']].filter(function (f) { return f[1]; });
    if (facts.length) box.appendChild(factList(facts));
    return box;
  }
  function factList(facts) {
    var dl = h('dl', { class: 'vw-facts' });
    facts.forEach(function (f) { if (f[1]) { dl.appendChild(h('dt', { text: f[0] })); dl.appendChild(h('dd', { text: f[1] })); } });
    return dl;
  }
  function show(inv, issues, fileName, fromPDF) {
    var P = profileOf(inv.spec), T = inv.totals, cur = inv.currency || 'EUR';
    var errors = issues.filter(function (i) { return i.level === 'error'; }), warnings = issues.filter(function (i) { return i.level === 'warning'; });
    var out = h('div', { class: 'vw-result' });

    var verdict = h('div', { class: 'vw-verdict ' + (errors.length ? 'bad' : 'good'), role: 'status' },
      h('strong', { text: errors.length ? (errors.length === 1 ? '1 Fehler gefunden' : errors.length + ' Fehler gefunden') : 'Keine Fehler gefunden' }),
      h('span', { text: (fromPDF ? 'ZUGFeRD-PDF' : 'XML-Datei') + ' · ' + P.name + ' · ' + inv.syntax + (warnings.length ? ' · ' + warnings.length + (warnings.length === 1 ? ' Hinweis' : ' Hinweise') : '') }));
    out.appendChild(verdict);
    if (issues.length) {
      var list = h('ul', { class: 'vw-issues' });
      errors.concat(warnings).forEach(function (i) {
        list.appendChild(h('li', { class: i.level }, h('span', { class: 'vw-code', text: i.code }), h('span', { text: i.text })));
      });
      out.appendChild(list);
    }
    out.appendChild(h('p', { class: 'small', text: 'Geprüft nach EN 16931' + (P.xrechnung ? ', XRechnung 3.0' : '') + ' und § 14 UStG. Regelstand: ' + RULES_DATE + '. Datei: ' + fileName }));

    var paper = h('div', { class: 'vw-paper' });
    paper.appendChild(h('div', { class: 'vw-head' },
      h('div', null, h('p', { class: 'vw-kind', text: TYPES[inv.type] || 'Rechnung' }), h('p', { class: 'vw-number', text: inv.number || '(ohne Nummer)' })),
      factList([['Rechnungsdatum', date(inv.issued)], ['Fällig am', date(inv.due)], ['Leistungsdatum', date(inv.delivered)],
        ['Leistungszeitraum', inv.periodStart || inv.periodEnd ? date(inv.periodStart) + ' bis ' + date(inv.periodEnd) : ''],
        ['Leitweg-ID / Referenz', inv.buyerRef], ['Bestellnummer', inv.order], ['Bezug auf Rechnung', inv.preceding]])));
    paper.appendChild(h('div', { class: 'vw-parties' }, partyBox('Rechnungssteller', inv.seller), partyBox('Rechnungsempfänger', inv.buyer)));

    if (inv.lines.length) {
      var table = h('table', { class: 'vw-lines' }, h('thead', null, h('tr', null, h('th', { text: 'Pos.' }), h('th', { text: 'Bezeichnung' }),
        h('th', { class: 'r', text: 'Menge' }), h('th', { class: 'r', text: 'Einzelpreis' }), h('th', { class: 'r', text: 'USt' }), h('th', { class: 'r', text: 'Netto' }))));
      var body = h('tbody');
      inv.lines.forEach(function (l, i) {
        var name = h('td', null, h('strong', { text: l.name || '(ohne Bezeichnung)' }));
        if (l.description) name.appendChild(h('span', { class: 'vw-desc', text: l.description }));
        l.allowances.forEach(function (a) { name.appendChild(h('span', { class: 'vw-desc', text: (a.charge ? 'Zuschlag' : 'Rabatt') + (a.reason ? ' ' + a.reason : '') + ': ' + money(a.amount, cur) })); });
        body.appendChild(h('tr', null, h('td', { text: l.id || String(i + 1) }), name,
          h('td', { class: 'r', text: l.quantity == null ? '' : plainNumber(l.quantity) + ' ' + (UNITS[l.unit] || l.unit) }),
          h('td', { class: 'r', text: money(l.price, cur) }),
          h('td', { class: 'r', text: l.rate != null ? plainNumber(l.rate, 2) + ' %' : (l.category || '') }),
          h('td', { class: 'r', text: money(l.net, cur) })));
      });
      table.appendChild(body);
      paper.appendChild(h('div', { class: 'table' }, table));
    }

    var sums = h('table', { class: 'vw-sums' });
    function row(label, value, strong) {
      if (value == null) return;
      sums.appendChild(h('tr', strong ? { class: 'total' } : null, h('td', { text: label }), h('td', { class: 'r', text: money(value, cur) })));
    }
    row('Summe der Positionen', T.lines);
    inv.allowances.forEach(function (a) { row((a.charge ? 'Zuschlag' : 'Rabatt') + (a.reason ? ' ' + a.reason : ''), a.charge ? a.amount : -a.amount); });
    row('Nettobetrag', T.net);
    inv.taxes.forEach(function (t) {
      var label = t.category === 'S' || t.rate ? 'Umsatzsteuer ' + plainNumber(t.rate || 0, 2) + ' %' : 'Umsatzsteuer (' + (CATEGORIES[t.category] || t.category) + ')';
      row(label, t.tax);
    });
    row('Bruttobetrag', T.gross, !(T.prepaid || T.rounding));
    if (T.prepaid) row('Bereits gezahlt', -T.prepaid);
    if (T.rounding) row('Rundung', T.rounding);
    if (T.prepaid || T.rounding) row('Zahlbetrag', T.payable, true);
    paper.appendChild(sums);

    var reasons = inv.taxes.map(function (t) { return t.reason; }).filter(Boolean);
    var pay = [];
    inv.means.forEach(function (m) {
      pay.push(['Zahlungsart', MEANS[m.code] || m.code]);
      pay.push(['IBAN', m.iban.replace(/\s+/g, '').replace(/(.{4})/g, '$1 ').trim()]);
      pay.push(['BIC', m.bic]); pay.push(['Kontoinhaber', m.holder]);
      pay.push(['IBAN des Zahlers', m.debtorIban]);
    });
    pay.push(['Verwendungszweck', inv.reference], ['Mandatsreferenz', inv.mandate], ['Gläubiger-ID', inv.creditorId], ['Zahlungsbedingungen', inv.terms.join(' ')]);
    pay = pay.filter(function (f) { return f[1]; });
    if (pay.length) paper.appendChild(h('div', { class: 'vw-block' }, h('h4', { text: 'Zahlung' }), factList(pay)));
    if (reasons.length || inv.notes.length) {
      var notes = h('div', { class: 'vw-block' }, h('h4', { text: 'Hinweise auf der Rechnung' }));
      reasons.concat(inv.notes).forEach(function (n) { notes.appendChild(h('p', { text: n })); });
      paper.appendChild(notes);
    }
    out.appendChild(paper);

    var rules = h('details', { class: 'vw-rules' }, h('summary', { text: 'Diese Regeln wurden geprüft' }));
    var ul = h('ul');
    CHECKED.forEach(function (r) { if (P.xrechnung || !/BR-DE|PEPPOL/.test(r[0])) ul.appendChild(h('li', null, h('strong', { text: r[0] + ': ' }), r[1])); });
    rules.appendChild(ul);
    out.appendChild(rules);

    var actions = h('p', { class: 'vw-actions' }), again = h('button', { type: 'button', class: 'vw-btn ghost', text: 'Andere Datei prüfen' }),
      print = h('button', { type: 'button', class: 'vw-btn ghost', text: 'Drucken oder als PDF sichern' });
    again.addEventListener('click', function () { result.replaceChildren(); drop.hidden = false; sampleLine.hidden = false; drop.scrollIntoView({ block: 'center' }); });
    print.addEventListener('click', function () { window.print(); });
    actions.appendChild(again); actions.appendChild(print);
    out.appendChild(actions);

    result.replaceChildren(out);
    drop.hidden = true; sampleLine.hidden = true;
    signal(inv, P, errors.length, fromPDF);
  }
  function fail(message) {
    result.replaceChildren(h('div', { class: 'vw-verdict bad', role: 'alert' }, h('strong', { text: 'Die Datei lässt sich nicht als E-Rechnung lesen' }), h('span', { text: message })));
  }
  /* Anonymous count for the site's statistics: the kind of file and the result, nothing from the invoice.
     The site's statistics script (TelemetryDeck WebSDK 1.1) can only count a page view, once, when the page
     loads; it has no call for anything else. So a checked file is counted the same way, as a view of a page
     that does not exist: /e-rechnung-viewer/geprueft/<pdf|xml>/<fehler|ok>/. It shows under "Paths". */
  function signal(inv, P, errors, fromPDF) {
    try {
      var tag = document.querySelector('script[data-app-id]');
      if (!tag) return;
      var local = /^localhost$|^127(\.\d+){0,2}\.\d+$|^\[::1?]$/.test(location.hostname) || location.protocol === 'file:';
      var body = { appID: tag.dataset.appId, referrer: '', telemetryClientVersion: 'WebSDK 1.1.0', locale: navigator.language,
        url: location.origin + '/e-rechnung-viewer/geprueft/' + (fromPDF ? 'pdf' : 'xml') + '/' + (errors ? 'fehler' : 'ok') + '/' };
      if (local) body.isTestMode = true;
      fetch('https://nom.telemetrydeck.com/v2/w/', { method: 'POST', mode: 'cors', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).catch(function () {});
    } catch (e) {}
  }

  function open(file) {
    if (!file) return;
    if (file.size > 30 * 1024 * 1024) { fail('Die Datei ist größer als 30 MB.'); return; }
    result.replaceChildren(h('p', { class: 'small', text: 'Die Datei wird gelesen …' }));
    file.arrayBuffer().then(function (buffer) {
      var bytes = new Uint8Array(buffer), isPDF = latin1(bytes, 0, 1024).indexOf('%PDF-') !== -1;
      return (isPDF ? xmlFromPDF(bytes) : Promise.resolve(bytes)).then(function (xml) {
        var inv = parseXML(decodeXML(xml));
        show(inv, check(inv), file.name, isPDF);
      });
    }).catch(function (e) {
      fail(e && e.message === 'alt' ? 'Ihr Browser ist zu alt, um ein ZUGFeRD-PDF zu öffnen. Bitte nutzen Sie eine aktuelle Version von Safari, Chrome, Edge oder Firefox.'
        : (e && e.message) || 'Unbekannter Fehler beim Lesen der Datei.');
    });
  }

  // ---------- the page ----------
  var input = h('input', { type: 'file', accept: '.xml,.pdf,application/pdf,text/xml,application/xml', id: 'vw-file', class: 'vw-input' });
  var drop = h('label', { class: 'vw-drop', for: 'vw-file' },
    h('span', { class: 'vw-drop-title', text: 'E-Rechnung hierher ziehen oder auswählen' }),
    h('span', { class: 'vw-drop-sub', text: 'ZUGFeRD-PDF oder XRechnung (XML). Die Datei bleibt auf Ihrem Gerät.' }),
    h('span', { class: 'vw-btn', text: 'Datei auswählen' }));
  var sample = h('button', { type: 'button', class: 'vw-link', text: 'Keine Datei zur Hand? Beispielrechnung ansehen' });
  var result = h('div', { id: 'vw-result', 'aria-live': 'polite' });
  var sampleLine = h('p', { class: 'vw-sample' }, sample);
  root.replaceChildren(input, drop, sampleLine, result);

  input.addEventListener('change', function () { open(input.files[0]); input.value = ''; });
  ['dragenter', 'dragover'].forEach(function (name) {
    drop.addEventListener(name, function (e) { e.preventDefault(); drop.classList.add('over'); });
  });
  ['dragleave', 'drop'].forEach(function (name) {
    drop.addEventListener(name, function (e) { e.preventDefault(); drop.classList.remove('over'); });
  });
  drop.addEventListener('drop', function (e) { if (e.dataTransfer && e.dataTransfer.files.length) open(e.dataTransfer.files[0]); });
  window.addEventListener('dragover', function (e) { e.preventDefault(); });
  window.addEventListener('drop', function (e) { e.preventDefault(); });
  sample.addEventListener('click', function () {
    fetch(root.getAttribute('data-sample')).then(function (r) { return r.blob(); }).then(function (b) {
      open(new File([b], 'beispiel-xrechnung.xml', { type: 'application/xml' }));
    }).catch(function () { fail('Die Beispielrechnung konnte nicht geladen werden.'); });
  });
  window.nettumViewer = { open: open };
})();
