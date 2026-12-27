USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_bin, `doc` longtext CHECK (json_valid(`doc`))) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','app.ERROR: mail failed {"body":"Hello,\\nAnna"}');
