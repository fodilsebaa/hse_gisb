# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

OPERATION_SELECTION = [
    ('remise', 'Décharge (remise)'),
    ('restitution', 'Restitution'),
    ('autorisation', "Autorisation d'accès"),
]

CATEGORY_SELECTION = [
    ('it_equipment', 'Matériel informatique & puce'),
    ('naftal_card', 'Carte NAFTAL'),
    ('vehicle', 'Véhicule'),
    ('gps_access', 'Accès GPS'),
    ('digital_access', 'Accès systèmes numériques'),
]

STATE_SELECTION = [
    ('draft', 'Brouillon'),
    ('to_sign', 'À signer'),
    ('signed', 'En vigueur'),
    ('returned', 'Restitué / Révoqué'),
    ('cancel', 'Annulé'),
]

# catégorie -> code de séquence (cf. data/ir_sequence.xml)
SEQUENCE_BY_CATEGORY = {
    'it_equipment': 'gisb.handover.it',
    'naftal_card': 'gisb.handover.naftal',
    'vehicle': 'gisb.handover.vehicle',
    'gps_access': 'gisb.handover.access',
    'digital_access': 'gisb.handover.access',
}

#cdh hse
OPERATION_CATEGORY_MAP = {
    'remise': ['it_equipment', 'naftal_card'],                          # Décharge -> équipements, cartes NAFTAL
    'autorisation': ['digital_access', 'gps_access'],                   # Accès -> plateformes/sites, Accès GPS
    'restitution': ['it_equipment', 'naftal_card', 'vehicle'],          # Restitution -> équipements, cartes NAFTAL, véhicule
}
class GisbReturnReason(models.Model):
    _name = 'gisb.return.reason'
    _description = 'Motif de la restitution (configurable)'
    _rec_name = 'name'
    _order = 'id'

    code = fields.Char('Code', required=True, index=True, copy=False)
    name = fields.Char('Libellé', required=True)
    description = fields.Text('Description')
class GisbAccess(models.Model):
    _name = 'gisb.access'
    _description = "Système / Type d'accès (configurable)"
    _rec_name = 'name'

    code = fields.Char('Code', required=False, index=True, copy=False)
    name = fields.Char('Nom', required=True)
    # champs simples pour stocker séparément Système et Type d'accès (optionnels)
class GisbItemType(models.Model):
    _name = 'gisb.item.type'
    _description = 'Type de matériel'
    _rec_name = 'name'
    _order = 'id'

    code = fields.Char('Code', required=True, copy=False, index=True)
    name = fields.Char('Libellé', required=True)
    description = fields.Text('Description')
class GisbOperation(models.Model):
    _name = 'gisb.operation'
    _description = 'Opération configurables pour Handover'

    name = fields.Char('Libellé', required=True)
    code = fields.Char('Code', required=True, copy=False, index=True)
    description = fields.Text('Description')

class GisbCategory(models.Model):
    _name = 'gisb.category'
    _description = 'Catégorie configurables pour Handover'

    name = fields.Char('Libellé', required=True)
    code = fields.Char('Code', required=True, copy=False, index=True)
    sequence_code = fields.Char('Sequence Code', help="Code de séquence à utiliser pour la référence (ex: gisb.handover.it)")
    description = fields.Text('Description')
class GisbHandover(models.Model):
    _name = 'gisb.handover'
    _description = "Décharge / Restitution / Autorisation d'accès"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_doc desc, name desc'
    _rec_name = 'name'

    # ------------------------------------------------------------------
    # Champs communs
    # ------------------------------------------------------------------
    name = fields.Char('Référence', default='Nouveau', readonly=True, copy=False, tracking=True)
    # avant : operation = fields.Selection(...)
    operation_id = fields.Many2one('gisb.operation', string='Opération', required=True,
                                ondelete='restrict', tracking=True,
                                states={'draft': [('readonly', False)]}, readonly=True)

    # avant : category = fields.Selection(...)
    category_id = fields.Many2one('gisb.category', string='Catégorie', required=True,
                                ondelete='restrict', tracking=True,
                                states={'draft': [('readonly', False)]}, readonly=True)
    state = fields.Selection(STATE_SELECTION, string='État', default='draft',
                             tracking=True, readonly=True, copy=False)

    employee_id = fields.Many2one('hr.employee', string='Bénéficiaire', required=True,
                                  tracking=True, states={'draft': [('readonly', False)]}, readonly=True)
    job_id = fields.Many2one('hr.job', string='Fonction', related='employee_id.job_id', readonly=True, store=True)
    department_id = fields.Many2one('hr.department', string='Service / Département',
                                    related='employee_id.department_id', readonly=True, store=True)
    manager_id = fields.Many2one('hr.employee', string='Responsable hiérarchique',readonly=True,compute="_onchange_employee_id",store=True
                                 )
    gerant_id = fields.Many2one('hr.employee', string='Gérant',readonly=True,compute="_onchange_company_id"
                                )
    company_id = fields.Many2one('res.company', string='Société', required=True,readonly=True,
                                 default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    date_doc = fields.Date('Date du document', default=fields.Date.context_today, required=True,
                           states={'draft': [('readonly', False)]}, readonly=True)
    place = fields.Char('Lieu', default='Mesra', states={'draft': [('readonly', False)]}, readonly=True)
    note = fields.Text('Observations')

    line_ids = fields.One2many('gisb.handover.line', 'handover_id', string='Éléments',
                               states={'draft': [('readonly', False)], 'to_sign': [('readonly', False)]})

    # ------------------------------------------------------------------
    # Carte NAFTAL
    # ------------------------------------------------------------------
    naftal_card_number = fields.Char('Numéro de la carte NAFTAL',size=16)

    @api.constrains('naftal_card_number')
    def _check_naftal_card_number(self):
        for rec in self:
            if rec.naftal_card_number and not rec.naftal_card_number.isdigit():
                raise ValidationError('Le numéro de carte NAFTAL doit contenir uniquement des chiffres!')

    fuel_type = fields.Selection([
        ('gasoline', 'Gasoline'),
        ('diesel', 'Diesel'),
        ('lpg', 'LPG'),
        ('electric', 'Electric'),
        ('hybrid', 'Hybrid')
        ], string='Type de carburant',related='vehicle_id.fuel_type')
    monthly_ceiling = fields.Monetary('Plafond mensuel', currency_field='currency_id')
    currency_id = fields.Many2one(
        'res.currency',
        string='Devise',
        required=True,
        default=lambda self: self.env.company.currency_id and self.env.company.currency_id.id or False,
    )
    # ------------------------------------------------------------------
    # Véhicule  (partagé NAFTAL + véhicule)
    # ------------------------------------------------------------------
    vehicle_id = fields.Many2one('fleet.vehicle', string='Véhicule')
    vehicle_model_id = fields.Many2one('fleet.vehicle.model', string='Modèle',
                                       related='vehicle_id.model_id', readonly=True)
    license_plate = fields.Char('Immatriculation', related='vehicle_id.license_plate', readonly=True)
    vin_sn = fields.Char('N° de châssis (VIN)', related='vehicle_id.vin_sn', readonly=True)
    vehicle_color = fields.Char('Couleur', related='vehicle_id.color', readonly=True)
    odometer = fields.Float('Kilométrage à la remise/restitution')
    checklist_ids = fields.One2many('gisb.handover.checklist', 'handover_id', string='État général du véhicule')
    accessory_ids = fields.One2many('gisb.handover.accessory', 'handover_id', string='Accessoires et documents')

    # ------------------------------------------------------------------
    # Accès (GPS / numérique)
    # ------------------------------------------------------------------
    system_name = fields.Many2one(
        comodel_name='gisb.access',
        string="Système / Type d'accès",
        ondelete='set null',
    )
    access_user = fields.Char('Identifiant utilisateur')
    access_password = fields.Char('Mot de passe', groups='hse_gisb.group_handover_si',
                                  help="Confidentiel — visible uniquement par le Service Informatique. "
                                       "Jamais imprimé en clair sur le document.")
    #access_url = fields.Char('Application / Serveur / Site web')
    #legal_reference = fields.Char('Référence légale',
    #                              default='Loi n° 18-07 du 10 juin 2018 (protection des données)')

    # ------------------------------------------------------------------
    # Restitution
    # ------------------------------------------------------------------
    origin_handover_id = fields.Many2one('gisb.handover', string="Décharge d'origine",
                                     domain="[('operation_id.code','=','remise'),"
                                            "('category_id','=',category_id),"
                                            "('employee_id','=',employee_id),('state','=','signed')]")
    return_date = fields.Date('Date de restitution')
    return_condition = fields.Selection([('good', "En bon état"),
                                         ('damaged', 'Endommagée (préciser)'),('other', 'Autre (préciser)')], string='État à la restitution')
    return_condition_info = fields.Selection([('good_info', "En bon état de fonctionnement, conforme à l'usage normal."),
                                         ('damaged_info', 'Avec les réserves suivantes (usure anormale, dommage, pièce manquante)')], string='État à la restitution')
    restitution_issue_detail = fields.Text(string="Détails (si endommagé / autre)")

    @api.constrains('restitution_state', 'restitution_issue_detail')
    def _check_restitution_issue_detail(self):
        for rec in self:
            if rec.return_condition in ('damaged', 'other') and not rec.restitution_issue_detail:
                raise ValidationError("Veuillez préciser les détails lorsque l'état à la restitution est 'Endommagé' ou 'Autre'.")
    return_reason = fields.Many2one(
        comodel_name='gisb.return.reason',
        string='Motif de la restitution',
    )
    @api.constrains('category_id', 'category', 'restitution_date', 'restitution_state', 'restitution_reason')
    def _check_restitution_required(self):
        for rec in self:
            is_restitution = False
            # Vérification Many2one (préférée)
            if hasattr(rec, 'category_id') and rec.category_id:
                code = getattr(rec.category_id, 'code', False)
                if code == 'restitution':
                    is_restitution = True
            # Fallback si ancien champ selection 'category' encore utilisé
            if not is_restitution and hasattr(rec, 'category') and rec.category:
                if rec.category == 'restitution':
                    is_restitution = True

            if is_restitution:
                if not rec.return_date:
                    raise ValidationError("La date de restitution est requise pour la catégorie 'Restitution'.")
                if not rec.return_condition and rec.category=='naftal_card':
                    raise ValidationError("L'état à la restitution est requis pour la catégorie 'Restitution'.")
                if not rec.return_condition_info and rec.category=='it_equipment':
                    raise ValidationError("L'état à la restitution est requis pour la catégorie 'Restitution'.")
                if not rec.return_reason:
                    raise ValidationError("Le motif de la restitution est requis pour la catégorie 'Restitution'.")
    reserves_note = fields.Text('Détail des réserves')
    restitution_ids = fields.One2many('gisb.handover', 'origin_handover_id', string='Restitutions liées')
    restitution_count = fields.Integer(compute='_compute_restitution_count')

    # ------------------------------------------------------------------
    # Signatures électroniques (widget natif)
    # ------------------------------------------------------------------
    sign_beneficiary = fields.Binary('Signature bénéficiaire', copy=False)
    sign_manager = fields.Binary('Signature responsable', copy=False)
    sign_si = fields.Binary('Signature SI', copy=False)
    sign_gerant = fields.Binary('Signature gérant', copy=False)

    is_access = fields.Boolean(compute='_compute_flags', store=True)
    operation = fields.Char(string='Operation (code)', compute='_compute_op_cat', store=False)
    category = fields.Char(string='Category (code)', compute='_compute_op_cat', store=False)

    
    # Ajoutez ces champs dans la classe GisbHandover (par ex. après les champs de signature)
    doc_handover = fields.Binary('Document de décharge', attachment=True, copy=False)
    doc_handover_name = fields.Char('Nom fichier document de décharge', copy=False)

    doc_restitution = fields.Binary('Document de restitution', attachment=True, copy=False)
    doc_restitution_name = fields.Char('Nom fichier document de restitution', copy=False)
    @api.depends('operation_id', 'category_id')
    def _compute_op_cat(self):
        for rec in self:
            # si on a des Many2one operation_id / category_id, retourner leur code
            rec.operation = rec.operation_id.code if rec.operation_id else False
            rec.category = rec.category_id.code if rec.category_id else False
    #cdh hse
    @api.onchange('operation', 'operation_id')
    def _onchange_operation_filter_category(self):
        """Restreint dynamiquement les catégories affichées en fonction de l'opération.
        Fonctionne avec les deux variantes :
        - ancien champ selection 'operation' / 'category' (fallback)
        - nouveaux Many2one 'operation_id' / 'category_id' (préconisé)
        Retourne un domain pour category_id si présent, et corrige la valeur courante si elle n'est pas autorisée.
        """
        for rec in self:
            # déterminer le code d'opération (priorité au Many2one si présent)
            op_code = False
            if hasattr(rec, 'operation_id') and rec.operation_id:
                op_code = getattr(rec.operation_id, 'code', False)
            else:
                op_code = getattr(rec, 'operation', False)

            allowed_codes = OPERATION_CATEGORY_MAP.get(op_code, [])

            # Si on utilise des Many2one pour les catégories
            if hasattr(rec, 'category_id'):
                if allowed_codes:
                    cats = self.env['gisb.category'].search([('code', 'in', allowed_codes)])
                    domain = [('id', 'in', cats.ids)] if cats else [('id', 'in', [])]
                    # si la catégorie courante n'est pas autorisée, la réinitialiser à la première autorisée (si existante)
                    if rec.category_id and rec.category_id.code not in allowed_codes:
                        rec.category_id = cats and cats[0] or False
                    return {'domain': {'category_id': domain}}
                else:
                    # pas de restriction -> domaine vide
                    return {'domain': {'category_id': []}}

            # Fallback pour champs selection 'category' (si vous n'avez pas migré en Many2one)
            else:
                if allowed_codes:
                    # si la catégorie courante (code) n'est pas autorisée -> mettre la première autorisée
                    current_cat = getattr(rec, 'category', False)
                    if current_cat not in allowed_codes:
                        rec.category = allowed_codes[0]
                # Pas de domain possible pour selection -> on renvoie rien
                return {}
    @api.depends('company_id')
    def _onchange_company_id(self):
        for rec in self:
            rec.gerant_id = False
            manager_name = rec.company_id and getattr(rec.company_id, 'manager_name_fr', False)
            if manager_name:
                emp = self.env['hr.employee'].search([('name', 'ilike', manager_name)], limit=1)
                if emp:
                    rec.gerant_id = emp.id
    @api.depends('category_id')
    def _compute_flags(self):
        for rec in self:
            rec.is_access = bool(rec.category_id and rec.category_id.code in ('gps_access', 'digital_access'))

    @api.depends('restitution_ids')
    def _compute_restitution_count(self):
        for rec in self:
            rec.restitution_count = len(rec.restitution_ids)

    # ------------------------------------------------------------------
    # Onchange
    # ------------------------------------------------------------------
    @api.depends('employee_id')
    def _onchange_employee_id(self):
        for rec in self:
            if rec.employee_id and rec.employee_id.parent_id:
                rec.manager_id = rec.employee_id.parent_id

    @api.onchange('category_id')
    def _onchange_category(self):
        """Pré-remplit la checklist et les accessoires pour un véhicule.""" 
        if self.category_id and self.category_id.code == 'vehicle' and not self.checklist_ids:
            points = ['Carrosserie', 'Pneumatiques', 'Éclairage', 'Niveau carburant',
                      'Intérieur véhicule', 'Documents administratifs', 'Accessoires obligatoires']
            self.checklist_ids = [(0, 0, {'point': p}) for p in points]
        if self.category_id and self.category_id.code == 'vehicle' and not self.accessory_ids:
            accessories = ['Clé principale', 'Double des clés', 'Carte grise', 'Assurance',
                           "Carnet d'entretien", 'Kit de sécurité', 'Roue de secours',
                           'Cric et accessoires', 'Extincteur']
            self.accessory_ids = [(0, 0, {'name': a}) for a in accessories]

    @api.onchange('origin_handover_id')
    def _onchange_origin(self):
        if self.origin_handover_id:
            origin = self.origin_handover_id
            self.employee_id = origin.employee_id
            
            self.vehicle_id = origin.vehicle_id
            self.naftal_card_number = origin.naftal_card_number
            self.fuel_type = origin.fuel_type
            self.monthly_ceiling = origin.monthly_ceiling
            #self.system_name = origin.system_name
            #self.access_user = origin.access_user
            # recopie des lignes de matériel
            self.line_ids = [(0, 0, {
                'item_type': l.item_type, 'brand': l.brand, 'model': l.model,
                'serial': l.serial, 'accessory': l.accessory,
            }) for l in origin.line_ids]

    # ------------------------------------------------------------------
    # Séquence
    # ------------------------------------------------------------------
    @api.model
    def create(self, vals):
        # remplir gerant_id si pas présent (logique précédente) ...
        # gestion du nom / séquence
        if vals.get('category', False)=='naftal_card' and not vals.get('naftal_card_number', False):
            raise UserError('La Numéro de carte naftal est obligatoire!')
        if vals.get('naftal_card_number', False):
            if len(vals.get('naftal_card_number', False))!=16:
                raise UserError('La nombre des chiffres de Numéro de carte naftal doit étre egale a 16!')
            if not vals.get('naftal_card_number', False).isdigit():
                raise UserError('Le numéro de carte NAFTAL doit contenir uniquement des chiffres!')
        if vals.get('name', 'Nouveau') == 'Nouveau':
            operation_id = vals.get('operation_id')
            category_id = vals.get('category_id')
            origin_id = vals.get('origin_handover_id')
            if operation_id:
                operation = self.env['gisb.operation'].browse(operation_id)
                operation_code = operation.code
            else:
                operation_code = False
            if category_id:
                category = self.env['gisb.category'].browse(category_id)
                seq_code = category.sequence_code or 'gisb.handover.it'
            else:
                seq_code = 'gisb.handover.it'
            if operation_code == 'restitution' and origin_id:
                origin = self.browse(origin_id)
                vals['name'] = (origin.name or 'REST') + '-R'
            else:
                vals['name'] = self.env['ir.sequence'].next_by_code(seq_code) or 'Nouveau'
        return super(GisbHandover, self).create(vals)

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'cancel'):
                raise UserError(_("Suppression autorisée uniquement à l'état Brouillon ou Annulé."))
        return super(GisbHandover, self).unlink()

    # ------------------------------------------------------------------
    # Boutons / workflow
    # ------------------------------------------------------------------
    def button_confirm(self):
        for rec in self:
            if not rec.employee_id:
                raise UserError(_("Veuillez renseigner le bénéficiaire."))
            if rec.category_id.code == 'it_equipment' and not rec.line_ids:
                raise UserError(_("Veuillez ajouter au moins un élément de matériel."))
            rec.state = 'to_sign'

    def button_sign(self):
        for rec in self:
            if not rec.sign_beneficiary:
                raise UserError(_("La signature du bénéficiaire est obligatoire."))
            if not rec.sign_gerant:
                raise UserError(_("La signature du gérant est obligatoire."))
            if rec.is_access and not rec.sign_si:
                raise UserError(_("La signature du Service Informatique est obligatoire pour un accès."))
            rec.state = 'signed'

    def button_cancel(self):
        for rec in self:
            if rec.state == 'returned':
                raise UserError(_("Impossible d'annuler un document déjà restitué/révoqué."))
            rec.state = 'cancel'

    def button_draft(self):
        self.write({'state': 'draft'})

    def action_revoke_access(self):
        for rec in self:
            rec.return_date = fields.Date.context_today(rec)
            rec.state = 'returned'
            rec.message_post(body=_("Accès révoqué. Le Service Informatique doit procéder à la révocation effective."))

    def action_create_restitution(self):
        self.ensure_one()
        if self.operation_id and self.operation_id.code != 'remise':
            raise UserError(_("La restitution se crée à partir d'une décharge de remise."))
        operation = self.env['gisb.operation'].search([('code','=','restitution')])
        ctx = {
            'default_operation_id': operation,
            'default_category_id': self.category_id,
            'default_origin_handover_id': self.id,
            'default_employee_id': self.employee_id.id,
        }
        return {
            'name': _('Restitution'),
            'type': 'ir.actions.act_window',
            'res_model': 'gisb.handover',
            'view_mode': 'form',
            'target': 'current',
            'context': ctx,
        }

    def action_view_restitutions(self):
        self.ensure_one()
        return {
            'name': _('Restitutions liées'),
            'type': 'ir.actions.act_window',
            'res_model': 'gisb.handover',
            'view_mode': 'tree,form',
            'domain': [('origin_handover_id', '=', self.id)],
        }

    def action_print(self):
        self.ensure_one()
        return self.env.ref('hse_gisb.action_report_gisb_handover').report_action(self)


class GisbHandoverLine(models.Model):
    _name = 'gisb.handover.line'
    _description = "Ligne d'élément (décharge/restitution)"

    handover_id = fields.Many2one('gisb.handover', required=True, ondelete='cascade')
    item_type_id = fields.Many2one(
        comodel_name='gisb.item.type',
        string='Type de matériel',
        required=True,
        ondelete='restrict',
    )
    brand = fields.Char('Marque / Opérateur')
    model = fields.Char('Modèle')
    serial = fields.Char('Numéro / IMEI / N° SIM')
    accessory = fields.Char('Accessoire')
    observation = fields.Char('Observation')


class GisbHandoverChecklist(models.Model):
    _name = 'gisb.handover.checklist'
    _description = "Point de contrôle véhicule (restitution)"

    handover_id = fields.Many2one('gisb.handover', required=True, ondelete='cascade')
    point = fields.Char('Désignation', required=True)
    conform = fields.Boolean('Conforme')
    observation = fields.Char('Observation')


class GisbHandoverAccessory(models.Model):
    _name = 'gisb.handover.accessory'
    _description = "Accessoire / document véhicule"

    handover_id = fields.Many2one('gisb.handover', required=True, ondelete='cascade')
    name = fields.Char('Désignation', required=True)
    present = fields.Boolean('Présent / Restitué')
    observation = fields.Char('Observation')
