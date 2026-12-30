from flask import Flask

from usaon_benefit_tool._types import NodeType
from usaon_benefit_tool.constants.sankey import DUMMY_NODE_ID
from usaon_benefit_tool.models.tables import Assessment, AssessmentNode, Link, Node
from usaon_benefit_tool.util.sankey import sankey


def test_sankey_order_is_independent_of_relationship_order():
    nodes = [
        AssessmentNode(
            id=i,
            node=Node(id=i, type=NodeType.DATA_PRODUCT, short_name=f"Product {i}"),
        )
        for i in range(1, 6)
    ]
    source, first, second, _, _ = nodes
    Link(id=20, source_assessment_node=source, target_assessment_node=second)
    Link(id=10, source_assessment_node=source, target_assessment_node=first)
    assessment = Assessment(assessment_nodes=nodes)

    with Flask("usaon_benefit_tool").app_context():
        series = sankey(assessment)
        assessment.assessment_nodes.reverse()
        source.output_links.reverse()
        assert sankey(assessment) == series

    assert [node["id"] for node in series["nodes"]] == [
        DUMMY_NODE_ID,
        "data_product_1",
        "data_product_2",
        "data_product_3",
        "data_product_4",
        "data_product_5",
    ]
    assert [link["to"] for link in series["data"]] == [
        "data_product_4",
        "data_product_5",
        "data_product_2",
        "data_product_3",
    ]
