import K0Q.Graph

namespace K0Q

def uniqueNodeIds [K0Base B] (g : KnowledgeGraph B) : Prop :=
  g.nodes.Pairwise (fun a b => a.id ≠ b.id)

def uniqueEdgeIds [K0Base B] (g : KnowledgeGraph B) : Prop :=
  g.edges.Pairwise (fun a b => a.id ≠ b.id)

def endpointsExist [K0Base B] (g : KnowledgeGraph B) : Prop :=
  ∀ e ∈ g.edges,
    (∀ id ∈ e.tails, g.hasNode id = true) ∧
    (∀ id ∈ e.heads, g.hasNode id = true)

def edgesNonempty [K0Base B] (g : KnowledgeGraph B) : Prop :=
  ∀ e ∈ g.edges, e.tails ≠ [] ∧ e.heads ≠ []

structure GraphValid [K0Base B] (g : KnowledgeGraph B) : Prop where
  nodeIdsUnique : uniqueNodeIds g
  edgeIdsUnique : uniqueEdgeIds g
  endpoints : endpointsExist g
  nonemptyEndpoints : edgesNonempty g

theorem GraphValid.node_member_of_lookup [K0Base B] {g : KnowledgeGraph B}
    (_hg : GraphValid g) {id : NodeId B} {n : Node B}
    (h : g.node? id = some n) : n ∈ g.nodes := by
  unfold KnowledgeGraph.node? at h
  exact List.find?_some h |>.1

end K0Q
