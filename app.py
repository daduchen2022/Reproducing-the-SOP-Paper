import solara
from model import StandingOvationModel
from mesa.visualization import (
    Slider,
    SolaraViz,
    make_plot_component,
    make_space_component,
)
from mesa.visualization.components import AgentPortrayalStyle
from mesa.visualization.utils import update_counter

## Define agent portrayal: blue square if standing, light gray square if seated
def agent_portrayal(agent):
    return AgentPortrayalStyle(
        color="tab:blue" if agent.standing else "lightgray",
        marker="s",
        size=30,
    )

## List variable model parameters: seed, auditorium size, threshold, vision, update mode
model_params = {
    "seed": {
        "type": "InputText",
        "value": 42,
        "label": "Random Seed",
    },
    "width": Slider("Seats per row", value=20, min=5, max=40, step=1),
    "height": Slider("Number of rows", value=20, min=5, max=40, step=1),
    "threshold": Slider("Standing threshold T", value=0.5, min=0.0, max=1.0, step=0.05),
    "vision": {
        "type": "Select",
        "value": "Five Neighbors",
        "values": StandingOvationModel.vision_modes,
        "label": "Vision",
    },
    "update_mode": {
        "type": "Select",
        "value": "Async-Random",
        "values": StandingOvationModel.update_modes,
        "label": "Update mode",
    },
}

ovation_model = StandingOvationModel()
SpaceGraph = make_space_component(agent_portrayal, draw_grid=False)

## Different (vision, update_mode) combos give different trajectories.
## SM (% opposing current majority); stabilizes at paper's reported SM
SMPlot = make_plot_component({"SM": "tab:orange"})
## IE indicator (1 = current majority matches period-0 majority, else 0)
IEPlot = make_plot_component({"IE": "tab:green"})

## NI is one number per run, so it's a text panel, not a series.
## update_counter.get() makes Solara re-render this every model step.
@solara.component
def NIDisplay(model):
    update_counter.get()
    if model.first_steady_period is not None:
        line = f"**NI** = {model.first_steady_period}  *(steady state reached)*"
    else:
        flips = model.flips_this_step if model.flips_this_step is not None else 0
        line = f"**NI** = ?  *(period {model.period}, {flips} flips last step)*"
    return solara.Markdown(f"### Live metric (single number, not a series)\n\n{line}")

## Page components: spatial view + SM plot + IE plot + NI text
page = SolaraViz(
    ovation_model,
    components=[SpaceGraph, SMPlot, IEPlot, NIDisplay],
    model_params=model_params,
    name="Standing Ovation Problem (Miller & Page 2004)",
)
## Return page
page
