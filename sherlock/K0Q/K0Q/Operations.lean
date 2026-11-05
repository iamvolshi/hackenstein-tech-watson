import K0Q.Result

namespace K0Q

private def nodeRole? [K0Base B] (xs : List (Node B × Role)) (id : NodeId B) : Option Role :=
  (xs.find? (fun entry => entry.1.id == id)).map Prod.snd

private def edgeRole? [K0Base B] (xs : List (Edge B × Role)) (id : EdgeId B) : Option Role :=
  (xs.find? (fun entry => entry.1.id == id)).map Prod.snd

private def mergeNodeRoles [K0Base B]
    (g : KnowledgeGraph B) (a b : List (Node B × Role)) : List (Node B × Role) :=
  g.nodes.filterMap fun n =>
    match nodeRole? a n.id, nodeRole? b n.id with
    | none, none => none
    | some x, none | none, some x => some (n, x)
    | some x, some y => some (n, roleJoin x y)

private def mergeEdgeRoles [K0Base B]
    (g : KnowledgeGraph B) (a b : List (Edge B × Role)) : List (Edge B × Role) :=
  g.edges.filterMap fun e =>
    match edgeRole? a e.id, edgeRole? b e.id with
    | none, none => none
    | some x, none | none, some x => some (e, x)
    | some x, some y => some (e, roleJoin x y)

private def allIdsIn [DecidableEq α] (required available : List α) : Bool :=
  required.all (fun id => id ∈ available)

def cleanupResult [K0Base B] (g : KnowledgeGraph B) (r : QueryResult B) : QueryResult B :=
  let ns := g.nodes.filterMap fun n =>
    (nodeRole? r.nodeRoles n.id).map fun role => (n, role)
  let ids := ns.map (fun entry => entry.1.id)
  let es := g.edges.filterMap fun e =>
    if allIdsIn e.tails ids && allIdsIn e.heads ids then
      (edgeRole? r.edgeRoles e.id).map fun role => (e, role)
    else none
  { r with epoch := g.epoch, nodeRoles := ns, edgeRoles := es }

def unionResult [K0Base B] (g : KnowledgeGraph B) (a b : QueryResult B) : QueryResult B :=
  cleanupResult g {
    epoch := g.epoch
    nodeRoles := mergeNodeRoles g a.nodeRoles b.nodeRoles
    edgeRoles := mergeEdgeRoles g a.edgeRoles b.edgeRoles
    projectedAttrs := (a.projectedAttrs ++ b.projectedAttrs).eraseDups
    closureMode := if a.closureMode == b.closureMode then a.closureMode else .open }

def intersectResult [K0Base B] (g : KnowledgeGraph B) (a b : QueryResult B) : QueryResult B :=
  cleanupResult g {
    epoch := g.epoch
    nodeRoles := g.nodes.filterMap fun n =>
      match nodeRole? a.nodeRoles n.id, nodeRole? b.nodeRoles n.id with
      | some x, some y => some (n, roleJoin x y)
      | _, _ => none
    edgeRoles := g.edges.filterMap fun e =>
      match edgeRole? a.edgeRoles e.id, edgeRole? b.edgeRoles e.id with
      | some x, some y => some (e, roleJoin x y)
      | _, _ => none
    projectedAttrs := a.projectedAttrs.filter fun x => x ∈ b.projectedAttrs
    closureMode := if a.closureMode == b.closureMode then a.closureMode else .open }

private def attrsContain [K0Base B] (attrs : List (AttrName B × Literal B))
    (name : AttrName B) (value : Literal B) : Bool :=
  attrs.any fun entry => entry.1 == name && entry.2 == value

def selectNodes [K0Base B] (g : KnowledgeGraph B) (test : Node B → Bool) : QueryResult B :=
  cleanupResult g { (QueryResult.empty g) with
    nodeRoles := (g.nodes.filter test).map (fun n => (n, .core)) }

def selectEdges [K0Base B] (g : KnowledgeGraph B) (test : Edge B → Bool) : QueryResult B :=
  let selected := g.edges.filter test
  let endpointIds := selected.flatMap fun e => e.tails ++ e.heads
  cleanupResult g { (QueryResult.empty g) with
    nodeRoles := (g.nodes.filter fun n => n.id ∈ endpointIds).map (fun n => (n, .core))
    edgeRoles := selected.map (fun e => (e, .core)) }

def restrictNodes [K0Base B] (g : KnowledgeGraph B) (r : QueryResult B)
    (test : Node B → Bool) : QueryResult B :=
  cleanupResult g { r with nodeRoles := r.nodeRoles.filter fun entry => test entry.1 }

def projectResult [K0Base B] (g : KnowledgeGraph B) (p : Projection B)
    (r : QueryResult B) : QueryResult B :=
  cleanupResult g { r with
    nodeRoles := r.nodeRoles.filter fun entry => entry.1.sort ∈ p.nodeSorts
    edgeRoles := r.edgeRoles.filter fun entry => entry.1.sort ∈ p.edgeSorts
    projectedAttrs := p.attrs }

def traverseResult [K0Base B] (g : KnowledgeGraph B) (sort : EdgeSort)
    (direction : Direction) (r : QueryResult B) : QueryResult B :=
  let ids := nodeIds r
  let selected := g.edges.filter fun e =>
    e.sort == sort && match direction with
      | .forward => e.tails.any fun id => id ∈ ids
      | .backward => e.heads.any fun id => id ∈ ids
  let endpoints := selected.flatMap fun e => e.tails ++ e.heads
  unionResult g r {
    epoch := g.epoch
    nodeRoles := (g.nodes.filter fun n => n.id ∈ endpoints).map (fun n => (n, .core))
    edgeRoles := selected.map (fun e => (e, .core))
    projectedAttrs := r.projectedAttrs
    closureMode := r.closureMode }

def derivational (sort : EdgeSort) : Bool :=
  sort == .producesRepresentation || sort == .usesInput || sort == .emitsSignal

def closureStep [K0Base B] (g : KnowledgeGraph B) (r : QueryResult B) : QueryResult B :=
  let ids := nodeIds r
  let incoming := g.edges.filter fun e =>
    derivational e.sort && e.heads.any fun id => id ∈ ids
  let ancestors := incoming.flatMap fun e => e.tails ++ e.heads
  unionResult g r {
    epoch := g.epoch
    nodeRoles := (g.nodes.filter fun n => n.id ∈ ancestors).map (fun n => (n, .closure))
    edgeRoles := incoming.map (fun e => (e, .closure))
    projectedAttrs := r.projectedAttrs
    closureMode := .provenance }

def provenanceClosureResult [K0Base B] (g : KnowledgeGraph B) (r : QueryResult B) : QueryResult B :=
  let closed := (List.range g.nodes.length).foldl (fun acc _ => closureStep g acc) r
  cleanupResult g { closed with closureMode := .provenance }

def boundaryResult [K0Base B] (g : KnowledgeGraph B) (r : QueryResult B) : QueryResult B :=
  cleanupResult g { r with closureMode := .boundary }

theorem cleanup_valid [K0Base B] (g : KnowledgeGraph B) (r : QueryResult B) :
    ResultValid g (cleanupResult g r) := by
  simp only [ResultValid, cleanupResult]
  simp
  constructor
  · intro n role hn
    simp_all
  · intro e role he
    simp_all

end K0Q
