from flask import Blueprint, Response, flash, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.orm import joinedload, selectinload, with_polymorphic

from usaon_benefit_tool import db
from usaon_benefit_tool._types import RoleName
from usaon_benefit_tool.forms import FORMS_BY_MODEL
from usaon_benefit_tool.models.tables import (
    Assessment,
    AssessmentNode,
    Node,
    NodeSubtypeOther,
    NodeSubtypeSocietalBenefitArea,
)
from usaon_benefit_tool.routes.assessment.link import assessment_link_bp
from usaon_benefit_tool.routes.assessment.links import assessment_links_bp
from usaon_benefit_tool.routes.assessment.node import assessment_node_bp
from usaon_benefit_tool.routes.assessment.nodes import (
    assessment_nodes_bp,
)
from usaon_benefit_tool.util.rbac import forbid_except_for_roles
from usaon_benefit_tool.util.sankey import sankey

assessment_bp = Blueprint(
    'assessment',
    __name__,
    url_prefix='/assessment/<string:assessment_id>',
)
assessment_bp.register_blueprint(assessment_links_bp)
assessment_bp.register_blueprint(assessment_link_bp)
assessment_bp.register_blueprint(assessment_nodes_bp)
assessment_bp.register_blueprint(assessment_node_bp)

Form = FORMS_BY_MODEL[Assessment]


@assessment_bp.route('')
@login_required
def get(assessment_id: str):
    """Display the assessment overview."""
    # Load both metadata subtypes and the diagram links in batches.
    node_types = with_polymorphic(
        Node,
        [NodeSubtypeOther, NodeSubtypeSocietalBenefitArea],
        aliased=True,
    )
    assessment = Assessment.query.options(
        selectinload(Assessment.assessment_nodes).options(
            joinedload(AssessmentNode.node.of_type(node_types)),
            selectinload(AssessmentNode.input_links),
            selectinload(AssessmentNode.output_links),
        ),
    ).get_or_404(assessment_id)
    show_node_tables = bool(assessment.assessment_nodes) and (
        current_user.role_id == RoleName.ADMIN
        or (
            not assessment.private
            and assessment.status_id not in {'private', 'archived'}
        )
    )
    return render_template(
        'assessment/overview.html',
        assessment=assessment,
        show_node_tables=show_node_tables,
        sankey_series=sankey(assessment),
    )


@assessment_bp.route('/edit', methods=['GET'])
@login_required
def edit(assessment_id: str):
    """Display the assessment edit page.

    TODO: Change to `/form` endpoint and return only a form, following HTMX pattern from
    elsewhere?
    """
    forbid_except_for_roles([RoleName.ADMIN])

    assessment = db.get_or_404(Assessment, assessment_id)

    form = Form(obj=assessment)
    return render_template(
        'assessment/edit.html',
        form=form,
        assessment=assessment,
    )


@assessment_bp.route('', methods=['PUT'])
@login_required
def put(assessment_id: str):
    """Update an assessment."""
    forbid_except_for_roles([RoleName.ADMIN])

    assessment = db.get_or_404(Assessment, assessment_id)
    form = Form(request.form, obj=assessment)

    if not form.validate():
        # TODO: Better messaging, HTMX communication
        return Response(status=400)

    form.populate_obj(assessment)
    db.session.add(assessment)
    db.session.commit()

    flash(f"You have updated Assessment #{assessment.id}.", 'success')

    return Response(
        status=200,
        headers={
            'HX-Redirect': url_for(
                'assessment.get',
                assessment_id=assessment.id,
            ),
        },
    )


@assessment_bp.route('/user_guide', methods=['GET'])
@login_required
def user_guide(assessment_id: str):
    """Display the assessment user guide."""
    assessment = db.get_or_404(Assessment, assessment_id)
    return render_template(
        'assessment/user_guide.html',
        assessment=assessment,
    )
