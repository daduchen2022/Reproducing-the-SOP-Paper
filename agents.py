from mesa import Agent

class SeatAgent(Agent):
    def __init__(self, model, quality, threshold):
        ## Store quality assessment and standing threshold
        super().__init__(model)
        self.quality = quality
        self.threshold = threshold
        ## Period 0: stand iff perceived quality is at or above the threshold
        self.standing = quality >= threshold
        ## Used by synchronous updating: planned next state, applied later by commit()
        self.next_standing = self.standing

    ## Return every other agent that this agent can actually see right now.
    ## We work in relative offsets (dx, dy) from this agent's own seat, not in
    ## absolute (x, y) coordinates:
    ##     dx = -1  -> one seat to the left      dx = +1  -> one seat to the right
    ##     dy = -1  -> one row ahead             dy = +1  -> one row behind
    ## We use dy = -1 for "ahead" because y = 0 is the front row of the
    ## auditorium.
    def visible_neighbors(self):
        x, y = self.pos
        ## Both vision modes always include the immediate left and right neighbor
        offsets = [(-1, 0), (1, 0)]
        if self.model.vision == "Five Neighbors":
            ## Five Neighbors: also the three seats one row ahead
            ## (front-left, front-center, front-right).
            offsets += [(-1, -1), (0, -1), (1, -1)]
        else:
            ## Cones: a widening triangle from row y-1 (one row ahead) down
            ## to row 0 (the front row). Let k be "how many rows ahead";
            ## the row k ahead has 2k+1 visible columns, with dx running
            ## from -k to +k. So row 1 ahead has 3 seats, row 2 ahead has 5,
            ## row 3 ahead has 7.
            for k in range(1, y + 1):
                for dx in range(-k, k + 1):
                    offsets.append((dx, -k))
        ## Dealing with the edge cases:
        ##   1. If that absolute position is outside the auditorium, we drop it.
        ##      We clip at the boundary rather than wrapping around like a torus.
        ##   2. If it's inside, look up the agent there.
        result = []
        for dx, dy in offsets:
            nx, ny = x + dx, y + dy
            if 0 <= nx < self.model.width and 0 <= ny < self.model.height:
                contents = self.model.grid.get_cell_list_contents([(nx, ny)])
                if contents:
                    result.append(contents[0])
        return result

    ## Decide the next action and save it to next_standing, but do not flip yet.
    ## Every agent makes its decision while no one has moved.
    def plan(self):
        neighbors = self.visible_neighbors()
        ## No neighbors visible -> nothing to base a decision on
        if not neighbors:
            self.next_standing = self.standing
            return
        n_stand = sum(1 for n in neighbors if n.standing)
        n_sit = len(neighbors) - n_stand
        ## Majority rule, with a 50/50 coin flip on ties
        if n_stand > n_sit:
            self.next_standing = True
        elif n_sit > n_stand:
            self.next_standing = False
        else:
            self.next_standing = self.random.random() < 0.5

    ## Flip to what plan() decided.
    def commit(self):
        self.standing = self.next_standing

    ## Used by both async modes: plan + flip back-to-back, so the next
    ## agent to run sees the new state. Sync calls plan() and commit()
    ## separately instead, so all agents decide while no one has moved.
    def update(self):
        self.plan()
        self.commit()

    ## Fraction of visible neighbors doing the opposite of self. Used by
    ## Async-Incentive as the sorting.
    def disagreement(self):
        neighbors = self.visible_neighbors()
        if not neighbors:
            return 0
        n_diff = sum(1 for n in neighbors if n.standing != self.standing)
        return n_diff / len(neighbors)
