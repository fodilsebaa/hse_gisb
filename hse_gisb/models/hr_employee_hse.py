# -*- coding: utf-8 -*-
from odoo import models, fields


class HrEmployeeHSE(models.Model):
    _inherit = 'hr.employee'

    dotation_count = fields.Integer(
        string='Nombre de dotations',
        compute='_compute_dotation_count',
    )

    def _compute_dotation_count(self):
        for emp in self:
            emp.dotation_count = self.env['endowment.form'].search_count([('employee_id', '=', emp.id)])

    def action_view_dotations(self):
        self.ensure_one()
        return {
            'name': 'Dotations HSE',
            'type': 'ir.actions.act_window',
            'res_model': 'endowment.form',
            'view_mode': 'tree,form',
            'domain': [('employee_id', '=', self.id)],
            'context': {'default_employee_id': self.id},
        }

    # ------------------------------------------------------------------
    # Décharges / Restitutions / Autorisations d'accès
    # ------------------------------------------------------------------
    handover_count = fields.Integer(
        string='Nombre de décharges',
        compute='_compute_handover_count',
    )
    handover_active_count = fields.Integer(
        string='Biens / accès détenus',
        compute='_compute_handover_count',
        help="Décharges et autorisations en vigueur (non restituées / non révoquées).",
    )

    def _compute_handover_count(self):
        Handover = self.env['gisb.handover']
        for emp in self:
            emp.handover_count = Handover.search_count([('employee_id', '=', emp.id)])
            emp.handover_active_count = Handover.search_count([
                ('employee_id', '=', emp.id),
                ('operation', 'in', ('remise', 'autorisation')),
                ('state', '=', 'signed'),
            ])

    def action_view_handovers(self):
        self.ensure_one()
        return {
            'name': 'Décharges & Accès',
            'type': 'ir.actions.act_window',
            'res_model': 'gisb.handover',
            'view_mode': 'tree,form',
            'domain': [('employee_id', '=', self.id)],
            'context': {'default_employee_id': self.id},
        }
