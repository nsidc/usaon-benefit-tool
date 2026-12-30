"""Regression tests for the searchable object library table."""

import unittest
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

from jinja2 import (
    ChoiceLoader,
    DictLoader,
    Environment,
    FileSystemLoader,
    select_autoescape,
)

TEMPLATES = Path(__file__).resolve().parents[1] / 'usaon_benefit_tool' / 'templates'


class ObjectLibraryTest(unittest.TestCase):
    def render(self, role):
        # Exercise the real table template without a live database or login.
        env = Environment(
            loader=ChoiceLoader(
                [
                    DictLoader(
                        {
                            'base.html': (
                                '{% block content %}{% endblock %}'
                                '{% block scripts %}{% endblock %}'
                            ),
                            'bootstrap5/utils.html': (
                                '{% macro render_icon(name) %}{% endmacro %}'
                            ),
                        },
                    ),
                    FileSystemLoader(TEMPLATES),
                ],
            ),
            autoescape=select_autoescape(('html', 'j2')),
        )
        env.filters['humanize_enum'] = str
        env.filters['dateformat'] = str
        env.globals['url_for'] = lambda *_args, **_kwargs: '/'
        node = SimpleNamespace(
            id=161,
            title='Terminal Aerodrome Forecast',
            short_name='TAF',
            type=SimpleNamespace(value='application'),
            created_by=SimpleNamespace(email='test@example.invalid'),
            created_timestamp='2024-01-01',
            updated_timestamp='2024-01-02',
        )
        roles = SimpleNamespace(ADMIN='admin', RESPONDENT='respondent')
        return env.get_template('nodes.html').render(
            nodes=[node],
            current_user=SimpleNamespace(role_id=role),
            types=SimpleNamespace(RoleName=roles, NodeType=[]),
        )

    def test_short_name_is_searchable_table_data_for_all_roles(self):
        for role in ('admin', 'respondent', 'analyst'):
            with self.subTest(role=role):
                html = self.render(role)
                start = html.index('<table')
                end = html.index('</table>', start) + len('</table>')
                table = ElementTree.fromstring(html[start:end])
                headings = [
                    h.text.strip() for h in table.findall('thead/tr/th') if h.text
                ]
                cells = table.findall('tbody/tr/td')
                self.assertIn('Short name', headings)
                short_name = cells[headings.index('Short name')]
                self.assertEqual('TAF', ''.join(short_name.itertext()).strip())
                self.assertEqual(len(table.findall('thead/tr/th')), len(cells))
                self.assertEqual('Created by' in headings, role == 'admin')


if __name__ == '__main__':
    unittest.main()
