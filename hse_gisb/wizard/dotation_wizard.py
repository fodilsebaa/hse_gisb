## this file created by amine benzidane
## at 11:05  12/02/2023

from odoo import models, fields
from odoo.exceptions import UserError
from datetime import datetime, date
from logging import warning as w

TYPE_SELECTION = [
    ('new','Nouvelle dotation'),
    ('renewed','Renouvelement'),
   
]


class HrEndowmentWiz(models.TransientModel):
    _name = "hr.endowmen.wizard"

    date_from = fields.Date(
        string="Date de debut",
        
    )

    date_to = fields.Date(
        string="Date de fin",
        default=fields.Date.today,
    )

    all_employee = fields.Boolean(
        string="Tous les employées",
        default=True,
    )
    
    employee_ids = fields.Many2many(
        'hr.employee',
        string="Employées",
    )
    
    department_ids = fields.Many2one(
        string='Direction(s)',
        comodel_name='hr.department'

    )
    
    company_id = fields.Many2one(string='Société', comodel_name='res.company',
                                 required=True, default=lambda self: self.env.company)
    
    type_dotation = fields.Selection(selection=TYPE_SELECTION, string='Type')