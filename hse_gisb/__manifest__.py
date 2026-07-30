# -*- coding: utf-8 -*-
{
    'name': 'Module HSE GISB',
    'version': '13.0.0.0.0',
    'summary': 'Module HSE GISB',
    'category': 'hse',
    'author': 'Amine , bilal mehidi',
    'depends': ['base','hr','fleet','mail','stock','product'],
    'data': [
        #security
        'security/security.xml',
        'security/ir.model.access.csv',
        #data
        'data/dotation_data.xml',
        'data/ir_sequence.xml',
        #report
        'reports/dotation.xml',
        'reports/report_handover.xml',
        'reports/report_handover_vehicle.xml',
        'reports/report_handover_gps.xml',
        #Ajouté par Berriah zakaria
        'reports/report_header.xml',
        'reports/raport_decharge.xml',
        #view
        'views/dotation.xml',
        'views/hr_employee_hse_views.xml',
        'views/handover_views.xml',
        'views/hr_employee_views.xml',
        'views/handover_menus.xml',
      
        #wizard
        'wizard/dotation_wizard.xml',
        #rule
        'security/rule.xml'
    ],
    'license': 'LGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
