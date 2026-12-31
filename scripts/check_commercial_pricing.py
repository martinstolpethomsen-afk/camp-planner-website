"""Website copy and arithmetic acceptance checks. Does not implement app billing.

Usage: python3 scripts/check_commercial_pricing.py --root .
Run scripts/render_launch.py first. No remote requests or form submissions.
"""
from pathlib import Path
import argparse
import json
import re
import unittest
from bs4 import BeautifulSoup

EXPECTED_LANGS={'en','da','de','sv','no','fi'}
DAY_MARKERS={'en':'booked course day','da':'tilmeldt kursusdag',
 'de':'gebuchtem Kurstag','sv':'bokad kursdag','no':'påmeldt kursdag',
 'fi':'varattua kurssipäivää'}
VAT_MARKERS={'en':'VAT','da':'moms','de':'Mehrwertsteuer','sv':'Moms',
 'no':'Merverdiavgift','fi':'Arvonlisävero'}
EXPECTED_EXAMPLES=[(50,10000),(100,20000),(300,60000),(200,40000)]

def rate_errors(locale, price, vat):
    errors=[]
    if DAY_MARKERS[locale] not in price: errors.append('course-day unit missing')
    if not re.search(r'(?:€2\*|2 €\*)',price): errors.append('EUR 2 rate missing')
    if VAT_MARKERS[locale].lower() not in vat.lower(): errors.append('VAT caveat missing')
    return errors

def illustration_charge(booked_days, mode='participant_course_day'):
    """Arithmetic oracle for examples only; input is already billable days."""
    if any(type(n) is not int or n<1 for n in booked_days):
        raise ValueError('Examples require positive whole billable days')
    if mode=='participant_course_day': return 200*sum(booked_days)
    if mode=='participant_event': return 200*len(booked_days)
    raise ValueError('Explicit unit required')

def dom_errors(locale,soup,t):
    errors=[]
    pricing=soup.select_one('#pricing')
    if pricing is None: return ['pricing section missing']
    text=pricing.get_text(' ',strip=True)
    rate=pricing.select_one('.pricing-rate[aria-label]')
    if rate is None: errors.append('accessible rate missing')
    else:
        errors+=rate_errors(locale,rate.get_text(' ',strip=True),text)
        if rate.get('aria-label')!=t['price']: errors.append('accessible rate differs')
    for key in ['priceHeadline','price','priceVat','support','customerAgreements',
                'agreementExample','footnote','planNote','pendingTerms','examplesTitle','examplesNote']:
        if t[key] not in text: errors.append(f'missing localized {key}')
    vat=pricing.select_one('.pricing-vat')
    if vat is None or not vat.select_one('strong'): errors.append('prominent gross example missing')
    for old in ['Launch Plan','Core / Pro / Premium','Limited-time launch offer',
                'up to 100','op til 100','bis zu 100','upp till 100','opptil 100','enintään 100',
                'Free access in November and December 2026']:
        if old in text: errors.append(f'old commercial copy: {old}')
    rows=pricing.select('.pricing-examples tbody tr')
    if len(rows)!=4: errors.append('example count differs')
    for row,(days,net) in zip(rows,EXPECTED_EXAMPLES):
        cells=row.select('td')
        if len(cells)!=2 or cells[0].get_text(strip=True)!=str(days):
            errors.append('participant-day example differs')
        elif re.sub(r'[^0-9]','',cells[1].get_text())!=str(net//100):
            errors.append('example total differs')
    return errors

class CommercialPricingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config=json.loads((ROOT/'content/launch.json').read_text())
        cls.catalogue=json.loads((ROOT/'content/fi.json').read_text())['translations']

    def test_decision_and_no_automatic_billing_start(self):
        d=self.config['commercialDecision']
        self.assertEqual((d['currency'],d['unitAmountMinor'],d['standardUnit']),('EUR',200,'participant_course_day'))
        self.assertIsNone(d['effectiveFrom'])
        self.assertFalse(d['subscription'])
        self.assertEqual(d['billingActivation'],'not_implemented_by_website')
        self.assertIn('payment_start_and_pilot_transition',d['unresolved'])

    def test_individual_agreement_replaces_standard(self):
        d=self.config['commercialDecision']['specialCustomerAgreement']
        self.assertEqual((d['unitAmountMinor'],d['unit']),(200,'participant_event'))
        self.assertTrue(d['requiresExplicitAgreement'])
        self.assertTrue(d['replacesStandardRate'])

    def test_every_supported_website_locale(self):
        self.assertEqual(set(self.config['locales']),EXPECTED_LANGS)
        for lang,t in self.config['locales'].items():
            with self.subTest(lang=lang):
                self.assertEqual(rate_errors(lang,t['price'],t['footnote']),[])
                self.assertRegex(t['priceVat'],r'2[.,]50')
                self.assertIn('25',t['priceVat'])
                self.assertEqual(len(t['exampleLabels']),4)

    def test_finnish_catalogue_includes_new_english_strings(self):
        for key in ['text','priceHeadline','price','priceVat','support','customerAgreements',
                    'agreementExample','footnote','planNote','pendingTerms','examplesTitle','examplesNote']:
            with self.subTest(key=key):
                en=self.config['locales']['en'][key]
                self.assertEqual(self.catalogue[en],self.config['locales']['fi'][key])
        for key in ['exampleHeaders','exampleLabels']:
            for en,fi in zip(self.config['locales']['en'][key],self.config['locales']['fi'][key]):
                self.assertEqual(self.catalogue[en],fi)

    def test_rendered_pages_accessible_rate_vat_agreements_and_examples(self):
        for lang,t in self.config['locales'].items():
            with self.subTest(lang=lang):
                path=ROOT/('index.html' if lang=='en' else f'{lang}/index.html')
                soup=BeautifulSoup(path.read_text(),'html.parser')
                self.assertEqual(soup.html['lang'],lang)
                self.assertEqual(dom_errors(lang,soup,t),[])
                self.assertFalse(soup.select('.feature-matrix'))

    def test_example_data_has_independently_expected_totals(self):
        for row,(days,net) in zip(self.config['pricingExamples'],EXPECTED_EXAMPLES):
            self.assertEqual(sum(row['bookedDays']),days)
            self.assertEqual(row['participantDays'],days)
            self.assertEqual(row['netMinor'],net)
            self.assertEqual(illustration_charge(row['bookedDays']),net)
        self.assertEqual(len(self.config['pricingExamples']),4)

    def test_one_two_three_and_mixed_days(self):
        for days,expected in [([1],200),([2],400),([3],600),([1,3],800),([1]*50+[3]*50,40000)]:
            self.assertEqual(illustration_charge(days),expected)

    def test_special_event_price_not_added_to_daily_price(self):
        self.assertEqual(illustration_charge([3]*100),60000)
        self.assertEqual(illustration_charge([3]*100,'participant_event'),20000)
        self.assertEqual(illustration_charge([1,3],'participant_event'),400)
        self.assertEqual(illustration_charge([1],'participant_event'),200)

    def test_100_101_arithmetic_is_linear_pending_volume_terms(self):
        self.assertEqual(illustration_charge([3]*100),60000)
        self.assertEqual(illustration_charge([3]*101),60600)
        self.assertIn('over_100_participants_and_rate_validity',self.config['commercialDecision']['unresolved'])

    def test_danish_vat_example_arithmetic(self):
        self.assertEqual(200*125//100,250)
        self.assertEqual(60000*125//100,75000)
        self.assertEqual(20000*125//100,25000)

    def test_rejects_missing_day_and_vat_regressions_all_locales(self):
        for lang,t in self.config['locales'].items():
            self.assertTrue(rate_errors(lang,t['price'].replace(DAY_MARKERS[lang],''),t['footnote']))
            self.assertTrue(rate_errors(lang,t['price'],''))

    def test_rejects_corrupted_dom_example_and_finnish_fallback(self):
        t=self.config['locales']['en']
        soup=BeautifulSoup((ROOT/'index.html').read_text(),'html.parser')
        soup.select_one('.pricing-examples td:last-child').string='€999'
        self.assertIn('example total differs',dom_errors('en',soup,t))
        fi=self.config['locales']['fi']
        soup=BeautifulSoup((ROOT/'fi/index.html').read_text(),'html.parser')
        soup.select_one('.pricing-rate[aria-label]').string=t['price']
        self.assertIn('course-day unit missing',dom_errors('fi',soup,fi))

    def test_historical_launch_date_preserved_without_new_charge_date(self):
        self.assertEqual(self.config['launchDate'],'2026-11-01')
        self.assertEqual(self.config['commercialDecision']['historicalFreeAccessThrough'],'2026-12-31')
        for lang in EXPECTED_LANGS:
            p=ROOT/('index.html' if lang=='en' else f'{lang}/index.html')
            s=BeautifulSoup(p.read_text(),'html.parser')
            self.assertEqual(s.select_one('meta[name="camp-planner-launch-date"]')['content'],'2026-11-01')
            self.assertNotIn('2027-01-01',s.select_one('#pricing').get_text())

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    ROOT=parser.parse_args().root.resolve()
    unittest.main(argv=['check_commercial_pricing.py'],verbosity=2)
