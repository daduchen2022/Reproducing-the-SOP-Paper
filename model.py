from mesa import Model
from mesa.space import SingleGrid
from mesa.datacollection import DataCollector
from agents import SeatAgent

class StandingOvationModel(Model):
    ## Three updating mechanisms
    update_modes = ["Synchronous", "Async-Random", "Async-Incentive"]
    ## Two visibility structures
    vision_modes = ["Five Neighbors", "Cones"]

    ## Default is a 20x20 = 400-seat auditorium with T = 0.5,
    ## as in the paper. y = 0 is the front row.
    def __init__(self, width=20, height=20, threshold=0.5,
                 vision="Five Neighbors", update_mode="Async-Random", seed=None):
        ## Inherit seed property from parent class, ensuring it's an integer
        if seed is not None:
            seed = int(seed)
        super().__init__(rng=seed)
        ## Store parameters on the model
        self.width = width
        self.height = height
        self.threshold = threshold
        self.vision = vision
        self.update_mode = update_mode
        ## The auditorium is a finite rectangle, not a torus.
        self.grid = SingleGrid(width, height, torus=False)
        ## Place one agent in every seat with a quality drawn uniformly from [0, 1]
        for x in range(width):
            for y in range(height):
                quality = self.random.random()
                agent = SeatAgent(self, quality, threshold)
                self.grid.place_agent(agent, (x, y))

        ## Three summary statistics:
        ##   NI: period when the system first stops flipping (steady state).
        ##       Shown as text in the GUI.
        ##   SM: % currently doing the opposite of the current majority. Plotted.
        ##   IE: 1 if current majority matches period-0 majority, else 0. Plotted.
        ##       (Paper's IE is this averaged over many runs.)
        ## All three depend on both vision rule and update mode.
        self.period = 0
        ## Used by IE: which side was in the majority at period 0
        self.initial_majority_standing = self.majority_is_standing()
        ## How many agents flipped on the last step. 0 = steady period
        self.flips_this_step = None
        ## First period with 0 flips. Locked once set so NI doesn't get
        self.first_steady_period = None

        ## DataCollector reporters for the two time-series plots (SM and IE)
        self.datacollector = DataCollector(
            model_reporters={
                "SM": lambda m: m.current_SM(),
                "IE": lambda m: m.current_IE(),
            }
        )

        ## Record the initial (period 0) state
        self.datacollector.collect(self)
        ## Run continuously until stopped by the user
        self.running = True

    ## Define step, where behavior depends on update_mode
    def step(self):
        ## Advance period; remember who's standing now so we can count flips later
        self.period += 1
        before = [a.standing for a in self.agents]

        if self.update_mode == "Synchronous":
            ## Two-phase update: everyone plans based on current state, then everyone flips
            self.agents.do("plan")
            self.agents.do("commit")
        elif self.update_mode == "Async-Random":
            ## Random order; each agent reads the (possibly already-updated) state
            self.agents.shuffle_do("update")
        elif self.update_mode == "Async-Incentive":
            ## Order is fixed at the start of the period: agents most surrounded by
            ## the opposite action move first. Ties on disagreement are broken with
            ## an independent uniform random draw.
            self.agents.sort(
                key=lambda a: (a.disagreement(), self.random.random()),
                ascending=False,
            ).do("update")
        else:
            raise ValueError(f"Unknown update mode: {self.update_mode}")

        ## Count how many agents flipped this step. 0 flips = steady;
        ## record NI only the first time.
        after = [a.standing for a in self.agents]
        self.flips_this_step = sum(1 for b, a in zip(before, after) if b != a)
        if self.flips_this_step == 0 and self.first_steady_period is None:
            self.first_steady_period = self.period

        ## Collect data
        self.datacollector.collect(self)

    ## Check if the majority is currently standing. 50/50 ties count as standing.
    def majority_is_standing(self):
        n_stand = sum(1 for a in self.agents if a.standing)
        return n_stand >= len(self.agents) / 2

    ## SM: % of agents doing the opposite of the current majority (0-100)
    def current_SM(self):
        n = len(self.agents)
        if n == 0:
            return 0.0
        n_stand = sum(1 for a in self.agents if a.standing)
        n_sit = n - n_stand
        return 100 * min(n_stand, n_sit) / n

    ## IE indicator: 1 if current majority matches period-0 majority, else 0
    def current_IE(self):
        return 1 if self.majority_is_standing() == self.initial_majority_standing else 0
