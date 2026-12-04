"""The standard inspection checklist, copied from the phone app (app/src/lib/inspection.ts, Dec 2026).
Used only by the "Fill in the standard checklist" button on an empty list. After that the lists are the owner's."""

SECTIONS = [
    ('door', [
        ('foundation', 'Foundation', 'gfp', False),
        ('balance', 'Spring balance', 'condition', True),
        ('tube', 'Torsion tube', 'condition', True),
        ('drums', 'Drums', 'condition', True),
        ('pulleys', 'Pulleys', 'condition', True),
        ('cables', 'Cables', 'condition', True),
        ('end-bearings', 'End bearings', 'condition', False),
        ('center-bearing', 'Center bearing / plate', 'condition', False),
        ('hinges', 'Hinges', 'condition', False),
        ('top-fixture', 'Top fixture', 'condition', False),
        ('bottom-fixture', 'Bottom fixture', 'condition', True),
        ('struts', 'Struts', 'condition', False),
        ('rollers', 'Rollers', 'condition', False),
        ('track', 'Track', 'condition', False),
        ('panels', 'Panels', 'condition', False),
        ('windows', 'Windows', 'condition', False),
        ('bottom-seal', 'Bottom seal', 'condition', False),
        ('trim', 'Trim', 'condition', False),
    ]),
    ('motor', [
        ('drive', 'Belt / chain condition', 'gfp', False),
        ('gears', 'Drive gears', 'gfp', False),
        ('force', 'Force setting', 'compliance', False),
        ('limit', 'Limit setting', 'compliance', False),
        ('eyes', 'Safety eyes', 'compliance', False),
        ('board', 'Circuit board', 'passfail', False),
        ('keypad', 'Keypad', 'passfail', False),
        ('remote', 'Remote', 'passfail', False),
        ('wall-button', 'Wall button', 'passfail', False),
    ]),
    ('ul', [
        ('ul-operator', 'Gate operator approved to current UL 325 (check the operator label)', 'compliance', False),
        ('ul-signs', 'Warning signs on both sides of the gate area', 'compliance', False),
        ('ul-entrapment', 'All entrapment zones protected by 2 safety devices / obstruction tested', 'compliance', False),
        ('ul-other', 'Other entrapment areas', 'compliance', False),
    ]),
    ('slide', [
        ('slide-roller-covers', 'Roller covers on wheels', 'compliance', False),
        ('slide-mesh', 'Meshing installed up to 6 ft above grade if pickets are spaced 2 1/4" or more apart', 'compliance', False),
        ('slide-post-gap', 'Gap between gate and fence post less than 2 1/4" and protected with a safety device', 'compliance', False),
        ('slide-stops', 'Positive stops at both the fully open and fully closed positions', 'compliance', False),
        ('slide-receiver', 'Receiver guides recessed behind the receiver post (for receiver guides under 8 ft)', 'compliance', False),
    ]),
    ('swing', [
        ('swing-pivot', 'Distance from pivot point to column edge less than 4"', 'compliance', False),
        ('swing-wall', 'Distance from open gate to wall or column more than 16", or external entrapment protection provided', 'compliance', False),
    ]),
    ('astm', [
        ('astm-edges', 'Smooth bottom edges; no protrusion over 1/2" beyond the base of the gate', 'compliance', False),
        ('astm-controls', 'All access controls at least 6 ft from the gate', 'compliance', False),
        ('astm-tape', 'Barbed tape (razor wire) at least 8 ft above grade', 'compliance', False),
        ('astm-wire', 'Barbed wire at least 6 ft above grade', 'compliance', False),
        ('astm-pedestrian', 'Separate pedestrian gate, out of reach of the moving gate; vehicle gate for vehicles only', 'compliance', False),
        ('astm-disconnect', "Gate doesn't move on its own when disconnected from the operator", 'compliance', False),
        ('astm-falling', 'Gate kept from falling over if disconnected from its supports', 'compliance', False),
    ]),
]

MAKERS = [('door', ['Clopay', 'Amarr', 'Wayne Dalton', 'CHI', 'Raynor', 'Overhead Door', 'Martin', 'Garaga', 'Other']), ('motor', ['LiftMaster', 'Chamberlain', 'Genie', 'Linear', 'Craftsman', 'Marantec', 'Ryobi', 'Other'])]

RATINGS = [
    ('good', 'Good', 2),
    ('fair', 'Fair', 1),
    ('poor', 'Poor', 0),
    ('risk', 'Safety risk', 0),
    ('na', 'N/A', 0),
    ('compliant', 'Compliant', 1),
    ('non', 'Non-compliant', 0),
    ('pass', 'Pass', 1),
    ('fail', 'Fail', 0),
]

SCALES = {'condition': ['good', 'fair', 'poor', 'risk', 'na'], 'gfp': ['good', 'fair', 'poor'], 'compliance': ['compliant', 'non', 'na'], 'passfail': ['pass', 'fail', 'na']}
