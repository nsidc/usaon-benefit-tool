"""Assessment node metadata is available without following each diagram link."""

from http import HTTPStatus
from unittest.mock import patch

import pytest
from flask_login import FlaskLoginClient

from usaon_benefit_tool import create_app, db
from usaon_benefit_tool._types import NodeType, RoleName
from usaon_benefit_tool.constants.agreement import CURRENT_AGREEMENT_VERSION
from usaon_benefit_tool.models.tables import (
    Assessment,
    AssessmentNode,
    NodeSubtypeOther,
    NodeSubtypeSocietalBenefitArea,
    User,
)


@pytest.fixture()
def app(monkeypatch):
    monkeypatch.delenv('USAON_BENEFIT_TOOL_LOGIN_DISABLED', raising=False)
    with patch('usaon_benefit_tool.db_connstr', return_value='sqlite://'):
        application = create_app()
    application.config.update(TESTING=True)
    application.test_client_class = FlaskLoginClient

    with application.app_context():
        db.create_all()
        user = User(
            id=1,
            email='reader@example.test',
            name='Reader',
            role_id=RoleName.ANALYST,
            agreed_agreement_version=CURRENT_AGREEMENT_VERSION,
        )
        public = Assessment(id=1, title='Public', created_by=user)
        private = Assessment(id=2, title='Private', private=True, created_by=user)
        sensor = NodeSubtypeOther(
            type=NodeType.OBSERVING_SYSTEM,
            title='Sea ice station',
            short_name='Ice',
            created_by=user,
            organization='Polar team',
            funder='Science fund',
            funding_country='Finland',
            contact_information='polar@example.test',
            description='Ice <em>depth</em>',
            hypothetical=False,
        )
        benefit = NodeSubtypeSocietalBenefitArea(
            type=NodeType.SOCIETAL_BENEFIT_AREA,
            title='Travel safety',
            short_name='Safety',
            created_by=user,
            framework_name='Community framework',
        )
        db.session.add_all(
            [
                AssessmentNode(assessment=public, node=sensor),
                AssessmentNode(assessment=public, node=benefit),
                AssessmentNode(assessment=private, node=sensor),
                Assessment(id=3, title='Empty', created_by=user),
            ],
        )
        db.session.commit()
    yield application


def client_for(app, role_id):
    with app.app_context():
        user = db.session.get(User, 1)
        user.role_id = role_id
        db.session.commit()
        return app.test_client(user=user)


def test_unlinked_nodes_are_listed_by_subtype(app):
    response = client_for(app, RoleName.ANALYST).get('/assessment/1')
    assert response.status_code == HTTPStatus.OK
    page = response.get_data(as_text=True)
    assert 'View node data tables' in page
    tables = page.split('<details id="assessment-node-tables"', 1)[1].split(
        '</details>',
    )[0]
    expected_columns = 11 + 5
    assert tables.count('scope="col"') == expected_columns
    objects, benefits = tables.split('</table>', 1)
    for section in [objects, benefits]:
        assert section.count('scope="row"') == 1
    assert 'Ice &lt;em&gt;depth&lt;/em&gt;' in objects
    assert 'polar@example.test' in objects
    assert 'Observing System' in objects
    assert 'Travel safety' in benefits
    assert 'Community framework' in benefits
    assert 'None' not in tables


def test_private_metadata_and_empty_assessments(app):
    assert app.test_client().get('/assessment/1').status_code == HTTPStatus.FOUND
    client = client_for(app, RoleName.RESPONDENT)
    assert b'polar@example.test' not in client.get('/assessment/2').data
    assert b'View node data tables' not in client.get('/assessment/3').data
    admin = client_for(app, RoleName.ADMIN)
    assert b'polar@example.test' in admin.get('/assessment/2').data
