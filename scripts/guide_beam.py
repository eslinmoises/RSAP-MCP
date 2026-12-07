"""Viga biapoyada de la guía de la API: peso propio y MY en el centro.

Coordenadas en la unidad del proyecto nuevo (la guía usa 0 y 3, sección 0,50).
"""


def run(model, params):
    model.new_frame_2d()
    model.node(1, 0, 0, 0)
    model.node(2, 3, 0, 0)
    model.bar(1, 1, 2)
    model.pinned_supports("Support", [1, 2])
    model.concrete_rect_section("Beam 50*50", 0.5, 0.5, [1])
    model.self_weight(1, "SW")
    calculated = model.calculate()
    moment_y = model.bar_moment_y(1, 1, 0.5) if calculated else None
    return {
        "schema": "rsap.robot.guide_beam.v1",
        "calculation_succeeded": calculated,
        "result": {"bar_id": 1, "case_id": 1, "position": 0.5, "my": moment_y},
        "params": params,
    }
