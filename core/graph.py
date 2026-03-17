def build_graph(modules: list[dict]) -> dict:
    """
    Build a dependency graph from module analysis.
    Returns { nodes: [...], edges: [...] } suitable for D3.js.
    """
    LAYER_COLORS = {
        'ui':         '#00F5D4',
        'api':        '#FFB800',
        'service':    '#FF6B6B',
        'database':   '#A855F7',
        'middleware': '#3B82F6',
        'utility':    '#6B7280',
        'config':     '#F97316',
        'test':       '#22C55E',
    }

    COMPLEXITY_SIZE = {
        'low':    14,
        'medium': 20,
        'high':   28,
    }

    file_index = {m['path']: m for m in modules}

    nodes = []
    for m in modules:
        layer = m['analysis'].get('layer', 'utility')
        complexity = m['analysis'].get('complexity', 'medium')
        nodes.append({
            'id': m['path'],
            'label': m['path'].split('/')[-1],
            'full_path': m['path'],
            'layer': layer,
            'language': m['language'],
            'summary': m['analysis'].get('summary', ''),
            'color': LAYER_COLORS.get(layer, '#6B7280'),
            'size': COMPLEXITY_SIZE.get(complexity, 20),
        })

    # Build edges from import relationships
    edges = []
    seen_edges = set()

    for m in modules:
        src = m['path']
        for imp in m['imports']:
            # Normalize import: convert dots/slashes
            imp_normalized = imp.replace('.', '/').lower()

            for target_path in file_index:
                if target_path == src:
                    continue
                target_normalized = target_path.rsplit('.', 1)[0].lower()
                target_base = target_path.split('/')[-1].rsplit('.', 1)[0].lower()

                if (imp_normalized in target_normalized or
                        target_base in imp_normalized or
                        imp.lower() == target_base):
                    edge_key = tuple(sorted([src, target_path]))
                    if edge_key not in seen_edges:
                        seen_edges.add(edge_key)
                        edges.append({
                            'source': src,
                            'target': target_path,
                            'type': 'import'
                        })
                    break

    # Also add layer-based edges (service → database, api → service)
    layer_hierarchy = {
        'ui':         ['api', 'service'],
        'api':        ['service', 'middleware'],
        'service':    ['database', 'utility'],
        'middleware': ['service', 'utility'],
    }

    layer_groups = {}
    for m in modules:
        layer = m['analysis'].get('layer', 'utility')
        layer_groups.setdefault(layer, []).append(m['path'])

    for src_layer, target_layers in layer_hierarchy.items():
        src_files = layer_groups.get(src_layer, [])
        for target_layer in target_layers:
            target_files = layer_groups.get(target_layer, [])
            # Connect at most 2 representative edges per layer pair
            for i, src in enumerate(src_files[:2]):
                for tgt in target_files[:2]:
                    edge_key = tuple(sorted([src, tgt]))
                    if edge_key not in seen_edges:
                        seen_edges.add(edge_key)
                        edges.append({
                            'source': src,
                            'target': tgt,
                            'type': 'layer'
                        })

    return {
        'nodes': nodes,
        'edges': edges,
        'layer_colors': LAYER_COLORS,
    }
